import re
import sys
from pathlib import Path

import chromadb
from pypdf import PdfReader
from sentence_transformers import SentenceTransformer


BASE_DIR = Path(__file__).resolve().parent
ARQUIVO_PDF = BASE_DIR / "faq_projeto_exemplo.pdf"
PASTA_CHROMA = BASE_DIR / "chroma_db"

NOME_COLECAO = "faq_techstore"
MODELO_EMBEDDING = "paraphrase-multilingual-MiniLM-L12-v2"


TOTAL_ESPERADO = 15



def ler_texto_pdf(caminho):
   
    if not caminho.exists():
        print(f"ERRO: arquivo não encontrado: {caminho}")
        print("Confira se o PDF está na mesma pasta deste script.")
        raise SystemExit(1)

    leitor = PdfReader(str(caminho))
    paginas = [pagina.extract_text() or "" for pagina in leitor.pages]
    print(f"PDF lido: {len(paginas)} página(s).")

    
    return "\n".join(paginas)



def eh_titulo_de_secao(linha):
 
    return bool(re.match(r"^\d+\.\s+\S", linha)) and linha.isupper()


def eh_pergunta(linha):
    
    return linha.endswith("?") and not linha.startswith("-")


def juntar_linhas_da_resposta(linhas):
    
    itens = []
    for linha in linhas:
        if linha.startswith("- ") or not itens:
            itens.append(linha)         
        else:
            itens[-1] += " " + linha     
    itens = [re.sub(r"\s+", " ", item).strip() for item in itens]
    return "\n".join(itens)


def extrair_chunks(texto):
  
    blocos = []
    categoria_atual = None
    bloco_atual = None

    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue

        if eh_titulo_de_secao(linha):
            categoria_atual = linha
            bloco_atual = None
        elif eh_pergunta(linha) and categoria_atual:
            bloco_atual = {
                "categoria": categoria_atual,
                "pergunta": linha,
                "linhas": [],
            }
            blocos.append(bloco_atual)
        elif bloco_atual is not None:
            bloco_atual["linhas"].append(linha)
       

    chunks = []
    for numero, bloco in enumerate(blocos, start=1):
        resposta = juntar_linhas_da_resposta(bloco["linhas"])
        chunks.append({
            "id": f"faq-{numero:02d}",
            "categoria": bloco["categoria"],
            "pergunta": bloco["pergunta"],
            "resposta": resposta,
           
            "texto": f"Pergunta: {bloco['pergunta']}\nResposta: {resposta}",
        })
    return chunks



def gerar_embeddings(textos):
    """Transforma cada texto em um vetor de números (embedding)."""
    print(f"\nCarregando modelo de embeddings: {MODELO_EMBEDDING}")
    print("(Na primeira execução ele é baixado da internet; pode demorar.)")
    modelo = SentenceTransformer(MODELO_EMBEDDING)

    
    vetores = modelo.encode(textos, normalize_embeddings=True)
    print(f"Embeddings gerados: {len(vetores)} vetores de {len(vetores[0])} números cada.")
    return vetores.tolist()



def salvar_no_chroma(chunks, vetores):
    
    cliente = chromadb.PersistentClient(path=str(PASTA_CHROMA))


    try:
        cliente.delete_collection(NOME_COLECAO)
    except Exception:
        pass  

    colecao = cliente.create_collection(name=NOME_COLECAO)
    colecao.add(
        ids=[c["id"] for c in chunks],
        documents=[c["texto"] for c in chunks],
        embeddings=vetores,
        metadatas=[
            {
                "categoria": c["categoria"],
                "pergunta": c["pergunta"],
                "fonte": ARQUIVO_PDF.name,
            }
            for c in chunks
        ],
    )
    return colecao.count()



def main():
   
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    print("=" * 60)
    print("C1 - CHUNKS E BANCO VETORIAL (TechStore)")
    print("=" * 60)

    texto = ler_texto_pdf(ARQUIVO_PDF)
    chunks = extrair_chunks(texto)

    if not chunks:
        print("ERRO: nenhuma pergunta foi encontrada no PDF.")
        raise SystemExit(1)

    print(f"\nChunks criados: {len(chunks)}")
    if len(chunks) != TOTAL_ESPERADO:
        print(f"ATENÇÃO: esperávamos {TOTAL_ESPERADO} chunks. Confira o parser.")

    print("\nLista de chunks:")
    for c in chunks:
        print(f"  [{c['id']}] ({c['categoria']}) {c['pergunta']}")

    vetores = gerar_embeddings([c["texto"] for c in chunks])
    total_salvo = salvar_no_chroma(chunks, vetores)

    print("\n" + "=" * 60)
    print(f"Chunks criados:      {len(chunks)}")
    print(f"Chunks armazenados:  {total_salvo}")
    print(f"Banco vetorial em:   {PASTA_CHROMA}")
    if total_salvo == len(chunks):
        print("OK: todos os chunks foram armazenados no ChromaDB.")
    else:
        print("ATENÇÃO: a quantidade armazenada é diferente da criada.")
    print("=" * 60)


if __name__ == "__main__":
    main()