from typing import TypedDict
from pydantic import BaseModel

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

class State(TypedDict):
    base_questions: list[str] 
    current_question: str | None 
    current_answer: str | None 
    conversation_history: list[tuple[str,str]]

    # Number of consecutive questions asked by the model,
    # needed to keep the interview from getting too long.
    num_model_questions: int 

    evaluation: Evaluation | None 

class InterviewAgent: 

    def __init__(self, model, questions: list[str], user: str):
        self.graph = StateGraph(State)
        
        self.config = {
            "configurable": {
                "thread_id": user
            }
        }
        
        self.initial_state = State(
            base_questions=questions,
            current_question=None,
            current_answer=None,
            conversation_history=[],
            num_model_questions=0,
            evaluation=None
        )

        #
        # ---------- NODES ---------- 
        #  

        self.graph.add_node("entry_node", self.entry_node)
        self.graph.add_node("select_question", self.select_question)
        self.graph.add_node("call_model", self.call_model)
        self.graph.add_node("evaluate_interview", self.evaluate_interview)
        
        self.graph.set_entry_point("entry_node")

        #
        # ---------- EDGES ----------
        #

        self.graph.add_conditional_edges("entry_node",
                                         lambda s: (s["num_model_questions"] == 2 and 
                                                    len(s["base_questions"]) > 0 or s["current_answer"] is None),
                                         path_map={True:"select_question", 
                                                   False:"call_model"})

        self.graph.add_edge("select_question", END)

        self.graph.add_conditional_edges("call_model", 
                                         self.assess_interview_continuation,)
        
        self.graph.add_edge("evaluate_interview", END)

        # 
        # ---------- GRAPH ----------
        #

        memory = InMemorySaver()

        self.graph = self.graph.compile(checkpointer=memory)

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

    def entry_node(self, state):
        answer = state["current_answer"]

        if answer is not None:
            return {"conversation_history" : state["conversation_history"] + [(state["current_question"], answer)]}

        return {}
            
    def select_question(self, state: State):
        """
        This node only selects the next base question.
        """
        
        return {"base_questions": state["base_questions"][1:], 
                "current_question": state["base_questions"][0],
                "num_model_questions": 0}
 
    def call_model(self, state: State):
        """
        Calls the LLM to analyze the history and possibly ask additional  
        questions before moving on to the next base question.
        """

        history_str = "\n".join(
            "\n".join(pair)
            for pair in state["conversation_history"]
        )

        model_question = self.chat_chain.invoke({"conversation_history": history_str})
         
        return {"current_question": model_question,
                "num_model_questions": state["num_model_questions"]+1}

    def assess_interview_continuation(self, state: State):
        """
        If there are no more questions, routes the flow to the interview evaluation.
        """

        # Case where the model did not suggest any more questions
        if state["current_question"].strip() == "VAZIO":
            return "select_question" if len(state["base_questions"]) > 0 else "evaluate_interview"

        return END

    def evaluate_interview(self, state):
        """
        Sends the user's complete interview history to the model
        to perform the evaluation and generate the feedback.
        """
        history_str = "\n".join([
            "\n".join(pair)
            for pair in state["conversation_history"]
        ])
        
        evaluation = self.eval_chain.invoke({"conversation_history": history_str})

        return {"evaluation": evaluation}

    def run_agent(self, user_answer: str | None = None):

        if user_answer is None:
            return self.graph.invoke(self.initial_state, config=self.config)
            
        return self.graph.invoke({"current_answer": user_answer}, config=self.config)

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

    agent = InterviewAgent(model, questions=INTERVIEW_QUESTIONS, user="user_123")

    result = agent.run_agent()

    while result.get("evaluation") is None:
        print(50*'-'+'CURRENT QUESITON'+50*'-')
        print()
        print(result["current_question"]) 
        print()

        user_answer=input()

        result = agent.run_agent(user_answer)

    print(40*"-"+"EVALUATION"+40*"-")
    print(result["evaluation"].score)
    print(result["evaluation"].feedback)


