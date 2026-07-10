from pathlib import Path
from hiring_system.resume_evaluator import AvaliadorCurriculo

dir_vagas = Path("data/job_descriptions")
dir_curriculos = Path("data/resumes")

path_vagas = [str(f.absolute()) for f in dir_vagas.iterdir() if f.is_file()]
path_curriculos = [str(f.absolute()) for f in dir_curriculos.iterdir() if f.is_file()]

avaliadores = [AvaliadorCurriculo(path) for path in path_vagas]

for i, avaliador in enumerate(avaliadores):
    avaliacoes = []
    
    print(15*'-'+f"Vaga {i}"+15*'-')
    print()

    for j, path in enumerate(path_curriculos):
        print(15*'-'+f"Candidato {j}"+15*'-')

        avaliacao = avaliador.avalia_curriculo(path)
        avaliacoes.append(avaliacao)
    
        print(f"nota: {avaliacao.nota}")
        print(f"feedback: {avaliacao.feedback}")
        print()

    break
