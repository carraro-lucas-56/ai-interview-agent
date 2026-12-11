import uuid
from pydantic import BaseModel, Field

from fastapi import FastAPI, HTTPException
from langgraph.checkpoint.memory import InMemorySaver
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

from agent.graph import (InterviewAgent, 
                         EmptyQuestionListError,
                         InterviewAlreadyFinishedError,
                         InterviewNotFoundError,
                         UnsafeAnswerError,
                         EmptyAnswerError)
from agent.models import Evaluation

class InterviewStartResponse(BaseModel):
    first_question: str
    thread_id: uuid.UUID

class AgentOutputResponse(BaseModel):
    output: Evaluation | str

class AnswerRequest(BaseModel):
    user_answer: str

load_dotenv()

app = FastAPI()

model = ChatOpenAI(
        model="gpt-4o-mini",
        temperature=0.5)

checkpointer = InMemorySaver()

agent = InterviewAgent(model, checkpointer)

@app.post("/interviews")
def start_interview(interview_questions: list[str]):
    try:
        unique_id = uuid.uuid4()
        first_question = agent.start_interview(thread_id=unique_id, questions=interview_questions)
        
        return InterviewStartResponse(
            thread_id=unique_id,
            first_question=first_question
        )
    
    except EmptyQuestionListError as e:
        raise HTTPException(status_code=422, detail=f"{str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal Server Error {str(e)}")

@app.post("/interviews/{thread_id}/answers")
def answer_user(
    thread_id: uuid.UUID,
    answer_req: AnswerRequest):

    try:
        return AgentOutputResponse(
            output=agent.answer_user(thread_id=thread_id, user_answer=answer_req.user_answer)
        )
    except EmptyAnswerError as e:
        raise HTTPException(status_code=422, detail=f"{str(e)}")
    except InterviewNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"{str(e)}")
    except InterviewAlreadyFinishedError as e:
        raise HTTPException(status_code=409, detail=f"{str(e)}")
    except UnsafeAnswerError as e:
        raise HTTPException(status_code=403, detail=f"{str(e)}",)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal server error {str(e)}")
