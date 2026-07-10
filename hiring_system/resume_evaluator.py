import os
from pydantic import BaseModel

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI

from .prompts import *
from .utils import load

load_dotenv()

api_key = os.getenv("OPENAI_API_KEY")

class AvalicaoCurriculo(BaseModel):
    nota: int
    feedback: str

class AvaliadorCurriculo():
    def __init__(self, path_descricao_vaga: str):
        
        self.texto_descricao_vaga = load(path_descricao_vaga)

        prompt = ChatPromptTemplate.from_messages([
                        ("system", SYSTEM_HR_PROMPT),
                        ("human", HUMAM_HR_PROMPT)
        ])

        modelo = ChatOpenAI(
                        model="gpt-4o-mini",
                        temperature=0.2,
                    ).with_structured_output(AvalicaoCurriculo)

        self.chain = prompt | modelo

    def avalia_curriculo(self, path_curriculo: str) -> AvalicaoCurriculo:
        
        texto_curriculo = load(path_curriculo)

        return self.chain.invoke({
        "descricao_vaga": self.texto_descricao_vaga,
        "curriculo": texto_curriculo
    })

