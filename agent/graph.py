from typing import TypedDict
from pydantic import BaseModel

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END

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
    current_question: str 
    conversation_history: list[tuple[str,str]]

    # Number of consecutive questions asked by the model,
    # needed to keep the interview from getting too long.
    num_model_questions: int 

    evaluation: Evaluation 

class InterviewAgent: 

    def __init__(self, model):
        self.graph = StateGraph(State)

        #
        # ---------- NODES ---------- 
        #  

        self.graph.add_node("select_question", self.select_question)
        self.graph.add_node("collect_answer", self.collect_answer)
        self.graph.add_node("analyze_answer", self.call_model)
        self.graph.add_node("evaluate_interview", self.evaluate_interview)
        
        self.graph.set_entry_point("select_question")

        #
        # ---------- EDGES ----------
        #

        self.graph.add_edge("select_question", "collect_answer")

        # Go back to the base questions node if the model has already
        # reached the maximum number of questions
        self.graph.add_conditional_edges("collect_answer",
                                         lambda s: (s["num_model_questions"] == 2 and 
                                                    len(s["base_questions"]) > 0),
                                         path_map={True:"select_question", 
                                                   False:"analyze_answer"})
        
        self.graph.add_conditional_edges("analyze_answer", 
                                         self.assess_interview_continuation,)
        
        self.graph.add_edge("evaluate_interview", END)

        self.graph = self.graph.compile()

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

    def select_question(self, state: State):
        """
        This node only selects the next base question.
        """
        
        return {"base_questions": state["base_questions"][1:], 
                "current_question": state["base_questions"][0],
                "num_model_questions": 0}
 
    def collect_answer(self, state):
        """
        Collects the user's answer and updates the conversation history.
        """

        print(40*"-"+"CURRENT QUESTION"+40*"-")
        print(state["current_question"])

        answer = input("Answer: ")
        print()

        return {"conversation_history": state["conversation_history"] + [(state["current_question"],answer)]}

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

        return "collect_answer"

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

        print(40*"-"+"EVALUATION"+40*"-")
        print(evaluation.score)
        print(evaluation.feedback)

        return {"evaluation": evaluation}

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

    initial_state={
        "base_questions":INTERVIEW_QUESTIONS,
        "conversation_history": [],
        "num_model_questions":0
    }

    agent = InterviewAgent(model)

    agent.graph.invoke(initial_state)

