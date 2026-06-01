import openai
from CORE.config import OPENAI_API_KEY
from CORE.schemas import ReestructuracionItem

# Asignar la llave globalmente
openai.api_key = OPENAI_API_KEY

def get_embedding(texto: str) -> list:
    """Genera el vector semántico usando text-embedding-3-small"""
    respuesta = openai.embeddings.create(model="text-embedding-3-small", input=texto)
    return respuesta.data[0].embedding

def reconstruir_datos_desde_descripcion(descripcion: str, categoria: str):
    """Reconstruye el JSON perfecto a partir de un texto humano curado"""
    prompt = f"Lee esta descripción para un aviso de categoría '{categoria}'. Extrae un 'titulo_oficial' limpio y llena el bloque de metadatos. No inventes datos."
    respuesta = openai.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[{"role": "system", "content": prompt}, {"role": "user", "content": descripcion}],
        response_format=ReestructuracionItem,
        temperature=0.0
    )
    return respuesta.choices[0].message.parsed