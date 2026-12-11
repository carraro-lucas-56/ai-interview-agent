from pydantic import BaseModel
from typing import TypedDict

# maybe change it to TypedDict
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