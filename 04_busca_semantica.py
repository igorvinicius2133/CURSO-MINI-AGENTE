"""
04_busca_semantica.py  —  C2: Busca semântica

O que este script faz:
  1. Abre o banco vetorial criado pelo 03_chunks.py.
  2. Transforma a pergunta do usuário em um embedding (mesmo modelo do C1).
  3. Pede ao ChromaDB os chunks mais próximos desse embedding.
  4. Mostra no terminal o trecho encontrado.

Como executar:
  python 04_busca_semantica.py                      (roda 3 perguntas de teste)
  python 04_busca_semantica.py "sua pergunta aqui"  (roda a sua pergunta)
"""

import sys
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer

# ----------------------------------------------------------------------
# CONFIGURAÇÕES  (precisam ser IGUAIS às do 03_chunks.py)
# ----------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
PASTA_CHROMA = BASE_DIR / "chroma_db"
NOME_COLECAO = "faq_techstore"
MODELO_EMBEDDING = "paraphrase-multilingual-MiniLM-L12-v2"

N_RESULTADOS = 3 # quantos trechos o ChromaDB devolve por pergunta

# Perguntas escritas com palavras diferentes das do PDF, de propósito.
PERGUNTAS_TESTE = [
    "Quanto tempo demora para eu receber o dinheiro de volta se devolver o produto?",
    "Vocês abrem aos sábados?",
    "Esqueci minha senha, o que eu faço?",
]


# ----------------------------------------------------------------------
# ABRIR O BANCO
# ----------------------------------------------------------------------
def abrir_colecao():
    """Abre a coleção salva em chroma_db/ pelo 03_chunks.py."""
    if not PASTA_CHROMA.exists():
        print("ERRO: a pasta chroma_db/ não existe.")
        print("Rode primeiro:  python 03_chunks.py")
        raise SystemExit(1)

    cliente = chromadb.PersistentClient(path=str(PASTA_CHROMA))
    try:
        return cliente.get_collection(NOME_COLECAO)
    except Exception:
        print(f"ERRO: a coleção '{NOME_COLECAO}' não foi encontrada.")
        print("Rode primeiro:  python 03_chunks.py")
        raise SystemExit(1)


# ----------------------------------------------------------------------
# BUSCA SEMÂNTICA
# ----------------------------------------------------------------------
def buscar(colecao, modelo, pergunta, n_resultados=N_RESULTADOS):
    """Devolve os chunks mais parecidos (em significado) com a pergunta."""
    # 1) A pergunta vira um vetor, com o MESMO modelo usado nos chunks.
    vetor = modelo.encode([pergunta], normalize_embeddings=True).tolist()

    # 2) O ChromaDB compara esse vetor com os vetores guardados.
    resultado = colecao.query(query_embeddings=vetor, n_results=n_resultados)

    # 3) Organizamos a resposta numa lista de dicionários.
    encontrados = []
    for i in range(len(resultado["ids"][0])):
        distancia = resultado["distances"][0][i]
        encontrados.append({
            "id": resultado["ids"][0][i],
            "texto": resultado["documents"][0][i],
            "metadata": resultado["metadatas"][0][i],
            "distancia": distancia,
            # Com vetores normalizados, similaridade de cosseno = 1 - distância/2.
            # Quanto mais perto de 1, mais parecido o significado.
            "similaridade": 1 - distancia / 2,
        })
    return encontrados


def mostrar_resultados(pergunta, encontrados):
    """Mostra a pergunta e os trechos encontrados."""
    print("\n" + "=" * 60)
    print(f"PERGUNTA: {pergunta}")
    print("=" * 60)

    for posicao, achado in enumerate(encontrados, start=1):
        meta = achado["metadata"]
        print(
            f"\n#{posicao}  [{achado['id']}]  "
            f"similaridade: {achado['similaridade']:.3f}  "
            f"(distância: {achado['distancia']:.3f})"
        )
        print(f"Categoria: {meta['categoria']}")

        if posicao == 1:
            # O melhor resultado é mostrado por inteiro.
            print("TRECHO ENCONTRADO:")
            print(achado["texto"])
        else:
            # Os demais, só a pergunta do FAQ, para não poluir a tela.
            print(f"Pergunta do FAQ: {meta['pergunta']}")


# ----------------------------------------------------------------------
# PROGRAMA PRINCIPAL
# ----------------------------------------------------------------------
def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    print("=" * 60)
    print("C2 - BUSCA SEMÂNTICA (TechStore)")
    print("=" * 60)

    colecao = abrir_colecao()
    print(f"Banco aberto: {colecao.count()} chunks na coleção '{NOME_COLECAO}'.")

    print(f"Carregando modelo de embeddings: {MODELO_EMBEDDING}")
    modelo = SentenceTransformer(MODELO_EMBEDDING)

    # Se você escreveu uma pergunta depois do nome do script, usamos ela.
    # Senão, rodamos as perguntas de teste.
    if len(sys.argv) > 1:
        perguntas = [" ".join(sys.argv[1:])]
    else:
        perguntas = PERGUNTAS_TESTE

    for pergunta in perguntas:
        encontrados = buscar(colecao, modelo, pergunta)
        mostrar_resultados(pergunta, encontrados)

    print("\n" + "=" * 60)
    print("Busca concluída.")
    print("=" * 60)


if __name__ == "__main__":
    main()