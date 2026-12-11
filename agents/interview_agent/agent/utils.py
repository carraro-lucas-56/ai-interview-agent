import tempfile

import pytesseract
from pypdf import PdfReader
from PIL import Image

def load(path : str) -> str:
    """
    Function to extract the text from a pdf file
    """
    
    reader = PdfReader(path)
    extracted_text = []
    
    for page in reader.pages:
        
        extracted_text.extend(page.extract_text())

        for image_file_object in page.images:

            with tempfile.NamedTemporaryFile(mode="wb", delete=True) as temp_file:
                temp_file.write(image_file_object.data)
                
                image = Image.open(temp_file.name)

                extracted_text.extend(pytesseract.image_to_string(image, lang="por+eng"))

    return "".join(extracted_text)


#
# Base questions for conducting the interviews
#

INTERVIEW_QUESTIONS = [
    "Choose a complex or significant project where you wrote code —\n"
    "it can be from college, a personal project, or work. What did\n"
    "the project do, what technologies did you use, and why did you\n"
    "make the choices you did? Did you have to overcome any\n"
    "challenges or difficulties? Which ones? And how did you\n"
    "ensure technical quality?",
    
    "Describe an error or bug you encountered in a project and how\n"
    "you investigated it to resolve the issue. What did you do\n"
    "step-by-step to understand and fix the problem? Was there\n"
    "anything you learned from this experience?",
    
    "Tell me about a technology, tool, or programming concept that\n"
    "you learned on your own — without it being a course requirement.\n"
    "How did you learn it and what did you do with that knowledge?",
    
    "Cite a situation where you received difficult feedback — from a\n"
    "professor, peer, leader, or a selection process. How did you\n"
    "react and what changed after that?",
    
    "Describe a situation where you identified a problem in a project\n"
    "and took the initiative to propose or implement a solution\n"
    "without being asked. What happened?",
    
    "Have you ever come across a task or problem that seemed too big\n"
    "or complex to solve? How did you organize your approach and\n"
    "what did you do to move forward?",
    
    "Tell me about a group project that was challenging — due to\n"
    "conflicts, difficult dynamics, or differences in technical\n"
    "skills. What was your role and how did you contribute to\n"
    "the result?"
]

