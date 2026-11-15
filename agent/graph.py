from typing import TypedDict
from pydantic import BaseModel

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langgraph.graph import StateGraph, END

from prompts import (CHATBOT_HUMAN_PROMPT,
                     CHATBOT_SYSTEM_PROMPT,
                     INTERVIEW_EVALUATOR_HUMAN_PROMPT,
                     INTERVIEW_EVALUATOR_SYSTEM_PROMPT)
from utils import PERGUNTAS_ENTREVISTA

class Avalicao(BaseModel):
    nota: int
    feedback: str

class State(TypedDict):
    perguntas_base: list[str] 
    pergunta_atual: str 
    historico_conversa: list[tuple[str,str]]

    # Quantidade de perguntas consecutivas feitas pelo modelo,
    # necessário para não deixar a entrevista longa demais.
    num_perguntas_modelo: int 

    avalicao: Avalicao 

class InterviewAgent: 

    def __init__(self, modelo):
        self.graph = StateGraph(State)

        #
        # ---------- NÓS ---------- 
        #  

        self.graph.add_node("escolhe_pergunta", self.escolhe_pergunta)
        self.graph.add_node("coleta_resposta", self.coleta_resposta)
        self.graph.add_node("analisa_resposta", self.chama_modelo)
        self.graph.add_node("avalia_entrevista", self.avalia_entrevista)
        
        self.graph.set_entry_point("escolhe_pergunta")

        #
        # ---------- ARESTAS ----------
        #

        self.graph.add_edge("escolhe_pergunta", "coleta_resposta")

        # Volta para o nó de perguntas base caso o modelo ja tenha
        # atingido o número máximo de perguntas
        self.graph.add_conditional_edges("coleta_resposta",
                                         lambda s: (s["num_perguntas_modelo"] == 2 and 
                                                    len(s["perguntas_base"]) > 0),
                                         path_map={True:"escolhe_pergunta", 
                                                   False:"analisa_resposta"})
        
        self.graph.add_conditional_edges("analisa_resposta", 
                                         self.avalia_continuidade_entrevista,)
        
        self.graph.add_edge("avalia_entrevista", END)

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

        self.chat_chain = chat_system_prompt | modelo | StrOutputParser()
        self.eval_chain = evaluator_prompt | modelo.with_structured_output(Avalicao) 

    def escolhe_pergunta(self, state: State):
        """
        Este nó apenas seleciona a próxima pergunta base.
        """
        
        return {"perguntas_base": state["perguntas_base"][1:], 
                "pergunta_atual": state["perguntas_base"][0],
                "num_perguntas_modelo": 0}
 
    def coleta_resposta(self, state):
        """
        Coleta a resposta do usuario e atualiza o histórico da conversa.
        """

        print(40*"-"+"PERGUNTA ATUAL"+40*"-")
        print(state["pergunta_atual"])

        resposta = input("Resposta: ")
        print()

        return {"historico_conversa": state["historico_conversa"] + [(state["pergunta_atual"],resposta)]}

    def chama_modelo(self, state: State):
        """
        Chama o LLM para analisar a o historico e talvez fazer perguntas  
        adicionais antes de passar para a próxima pergunta base.
        """

        historico_str = "\n".join(
            "\n".join(par)
            for par in state["historico_conversa"]
        )

        pergunta_modelo = self.chat_chain.invoke({"historico_conversa": historico_str})
         
        return {"pergunta_atual": pergunta_modelo,
                "num_perguntas_modelo": state["num_perguntas_modelo"]+1}

    def avalia_continuidade_entrevista(self, state: State):
        """
        Se não houver mais perguntas, encaminha o fluxo para a avaliação da entrevista.
        """

        # Caso em que o modelo não sugeriu mais perguntas
        if state["pergunta_atual"].strip() == "VAZIO":
            return "escolhe_pergunta" if len(state["perguntas_base"]) > 0 else "avalia_entrevista"

        return "coleta_resposta"

    def avalia_entrevista(self, state):
        """
        Manda o historico completo da entrevista do usuário para o modelo
        fazer a avalição e gerar os feedbacks.
        """
        historico_str = "\n".join([
            "\n".join(par)
            for par in state["historico_conversa"]
        ])
        
        avaliacao = self.eval_chain.invoke({"historico_conversa": historico_str})

        print(40*"-"+"AVALIACAO"+40*"-")
        print(avaliacao.nota)
        print(avaliacao.feedback)

        return {"avalicao": avaliacao}

if __name__ == "__main__":
    # from langchain_ollama import ChatOllama
    from langchain_openai import ChatOpenAI
    from dotenv import load_dotenv

    load_dotenv()

    # modelo = ChatOllama(
    # model="gemma3:4b",c
    # temperature=0.2)
    
    modelo = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.5)

    initial_state={
        "perguntas_base":PERGUNTAS_ENTREVISTA,
        "historico_conversa": [],
        "num_perguntas_modelo":0
    }

    agent = InterviewAgent(modelo)

    agent.graph.invoke(initial_state)

