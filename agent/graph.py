from typing import TypedDict
from pydantic import BaseModel
from enum import Enum

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import InMemorySaver

from prompts import (CHATBOT_HUMAN_PROMPT,
                     CHATBOT_SYSTEM_PROMPT,
                     INTERVIEW_EVALUATOR_HUMAN_PROMPT,
                     INTERVIEW_EVALUATOR_SYSTEM_PROMPT)
from utils import INTERVIEW_QUESTIONS

class Evaluation(BaseModel):
    score: int
    feedback: str

class InterviewTurn(TypedDict):
    question: str | None
    answer: str | None
    is_base_question: bool

class State(TypedDict):
    base_questions: list[str]
    ongoing: bool 
    current_question: str | None 
    is_base_question: bool
    current_answer: str | None 
    conversation_history: list[InterviewTurn]

    # Number of consecutive questions asked by the model,
    # needed to keep the interview from getting too long.
    num_model_questions: int 

    evaluation: Evaluation | None 

class InterviewAgent: 

    def __init__(self, model, checkpointer) -> None:
        self.graph = StateGraph(State)
        
        #
        # ---------- NODES ---------- 
        #  

        self.graph.add_node("entry_node", self._entry_node)
        self.graph.add_node("select_question", self._select_question)
        self.graph.add_node("call_model", self._call_model)
        self.graph.add_node("evaluate_interview", self._evaluate_interview)
        
        self.graph.set_entry_point("entry_node")

        #
        # ---------- EDGES ----------
        #

        self.graph.add_conditional_edges("entry_node",
                                         self._should_call_llm)

        self.graph.add_edge("select_question", END)

        self.graph.add_conditional_edges("call_model", 
                                         self._assess_interview_continuation,)
        
        self.graph.add_edge("evaluate_interview", END)

        # 
        # ---------- GRAPH ----------
        #

        self.graph = self.graph.compile(checkpointer=checkpointer)

        # 
        # ---------- PROMPTS ----------
        #

        chat_system_prompt = ChatPromptTemplate.from_messages([
            ("system", CHATBOT_SYSTEM_PROMPT),
            ("human", CHATBOT_HUMAN_PROMPT)
        ])

        evaluator_prompt = ChatPromptTemplate.from_messages([
            ("system", INTERVIEW_EVALUATOR_SYSTEM_PROMPT),
            ("human", INTERVIEW_EVALUATOR_HUMAN_PROMPT)
        ])

        # 
        # ---------- CHAINS ----------
        #

        self.chat_chain = chat_system_prompt | model | StrOutputParser()
        self.eval_chain = evaluator_prompt | model.with_structured_output(Evaluation) 

    @staticmethod
    def _gen_history_str(conversation_history: list[InterviewTurn]) -> str:
        """
        Converts the role interview into a string.
        """
        return "\n\n".join(f"{"Base Question: " if turn["is_base_question"] else "Follow-up question: "}"+
                              f"{turn["question"]} \n\n"+ 
                              f"Candidate's answer: {turn["answer"]}\n"
                    for turn in conversation_history)
        
    def _entry_node(self, state):
        answer = state["current_answer"]

        if answer is not None:
            turn = InterviewTurn(
                question = state["current_question"],
                answer = state["current_answer"],
                is_base_question = state["is_base_question"]
            )
            return {"conversation_history" : state["conversation_history"] + [turn]}

        return {}
            
    def _select_question(self, state: State):
        """
        This node only selects the next base question.
        """
        
        return {"base_questions": state["base_questions"][1:], 
                "current_question": state["base_questions"][0],
                "is_base_question": True,
                "num_model_questions": 0}

    def _should_call_llm(self, state: State):
        if state["num_model_questions"] < 2 and state["current_answer"] is not None:
            return "call_model"

        return "select_question" if len(state["base_questions"]) > 0 else "evaluate_interview"

    def _call_model(self, state: State):
        """
        Calls the LLM to analyze the history and possibly ask additional  
        questions before moving on to the next base question.
        """

        history_str = self._gen_history_str(state["conversation_history"])
        
        model_question = self.chat_chain.invoke({"conversation_history": history_str})
         
        return {"current_question": model_question,
                "num_model_questions": state["num_model_questions"]+1,
                "is_base_question": False}

    def _assess_interview_continuation(self, state: State):
        """
        If there are no more questions, routes the flow to the interview evaluation.
        """

        # Case where the model did not suggest any more questions
        if state["current_question"].strip() == "VAZIO":
            return "select_question" if len(state["base_questions"]) > 0 else "evaluate_interview"

        return END

    def _evaluate_interview(self, state):
        """
        Sends the user's complete interview history to the model
        to perform the evaluation and generate the feedback.
        """

        history_str = self._gen_history_str(state["conversation_history"])
        
        evaluation = self.eval_chain.invoke({"conversation_history": history_str})

        return {"current_question": None,
                "current_answer": None,
                "ongoing": False,
                "evaluation": evaluation}

    def start_interview(self, thread_id: str, questions: list[str]) -> str:
        if not questions:
            raise Exception("Question list cannot be empty")
        
        initial_state = State(
            base_questions=questions,
            ongoing=True,
            current_question=None,
            is_base_question=True,
            current_answer=None,
            conversation_history=[],
            num_model_questions=0,
            evaluation=None
        )

        config = {
            "configurable": {
                "thread_id": thread_id
            }
        }

        curr_state = self.graph.invoke(initial_state, config=config)

        return curr_state["current_question"]

    def answer_user(self, thread_id: str, user_answer: str) -> str | Evaluation:
        config = {
            "configurable": {
                "thread_id": thread_id
            }
        }

        if "</transcript>" in user_answer:
            raise Exception("Unsafe answer")

        if user_answer.isspace() or user_answer == "":
            raise Exception("Empty answer")

        curr_state = self.graph.get_state(config=config)

        if not curr_state.values:
            raise Exception(f"Interview thread '{thread_id}' was never started")        

        if not curr_state.values["ongoing"]:
            raise Exception("Cannot provide input to a finished interview")

        curr_state = self.graph.invoke({"current_answer": user_answer}, config=config)

        return curr_state["current_question"] if curr_state["evaluation"] is None else curr_state["evaluation"] 

if __name__ == "__main__":
    # from langchain_ollama import ChatOllama
    from langchain_openai import ChatOpenAI
    from dotenv import load_dotenv

    load_dotenv()

    # model = ChatOllama(
    # model="gemma3:4b",c
    # temperature=0.2)

    model = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.5)

    checkpointer = InMemorySaver()

    agent = InterviewAgent(model, checkpointer)

    try:
        agent_output = agent.start_interview(thread_id="1", questions=INTERVIEW_QUESTIONS)
    except Exception as e:
        print(e)

    while isinstance(agent_output, str):
        print(50*'-'+'CURRENT QUESTION'+50*'-')
        print()
        print(agent_output) 
        print()

        user_answer=input()

        try:
            agent_output = agent.answer_user(thread_id="1", user_answer=user_answer)
        except Exception as e:
            print(e)

    print(40*"-"+"EVALUATION"+40*"-")
    print(agent_output.score)
    print(agent_output.feedback)


