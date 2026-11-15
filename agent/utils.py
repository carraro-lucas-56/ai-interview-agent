import tempfile

import pytesseract
from pypdf import PdfReader
from PIL import Image

def load(path : str) -> str:
    """
    Função para extrair o texto de um arquivo pdf
    """
    
    reader = PdfReader(path)
    texto_extraido = []
    
    for page in reader.pages:
        
        texto_extraido.extend(page.extract_text())

        for image_file_object in page.images:

            with tempfile.NamedTemporaryFile(mode="wb", delete=True) as temp_file:
                temp_file.write(image_file_object.data)
                
                imagem = Image.open(temp_file.name)

                texto_extraido.extend(pytesseract.image_to_string(imagem, lang="por+eng"))

    return "".join(texto_extraido)


#
# Perguntas base para realizar as entrevistas
#

PERGUNTAS_ENTREVISTA=[
"""
    Escolha um projeto complexo ou marcante em que você escreveu código — pode ser da faculdade, pessoal ou de 
    trabalho. O que o projeto fazia, quais tecnologias você usou e por que fez as escolhas que fez? Precisou superar 
    algum desafio ou dificuldade? Quais? E como você garantiu a qualidade técnica?
""", 

"""
    Descreva um erro ou bug que você encontrou em um projeto e como foi sua investigação para resolver. O 
    que você fez passo a passo para entender e corrigir o problema? Teve algo que aprendeu a partir disso?
""",

"""
    Me conte sobre uma tecnologia, ferramenta ou conceito de programação que você aprendeu por conta 
    própria — sem ser exigência de disciplina. Como aprendeu e o que fez com esse conhecimento?
"""
]

# """
#     Cite uma situação em que você recebeu um feedback difícil — de um professor, colega, líder ou processo 
#     seletivo. Como você reagiu e o que mudou depois disso?
# """,

# """
#     Descreva uma situação em que você identificou um problema em um projeto e tomou a iniciativa de 
#     propor ou implementar uma solução sem ser solicitado. O que aconteceu?
# """,

# """
#     Você já se deparou com uma tarefa ou problema que parecia muito grande ou complexo para 
#     resolver? Como organizou sua abordagem e o que fez para avançar?
# """,

# """
#     Conte sobre um trabalho em grupo que foi desafiador — por conflitos, dinâmica difícil ou 
#     diferença de nível técnico. Qual foi o seu papel e como contribuiu para o resultado
# """


