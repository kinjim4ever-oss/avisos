import streamlit as st
import json
import uuid
import sys
import os
import streamlit.components.v1 as components

# Añadir el directorio raíz al path para importar la carpeta CORE
root_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_path not in sys.path:
    sys.path.insert(0, root_path)

from CORE.db import get_db_connection
from CORE.ai_services import get_embedding, reconstruir_datos_desde_descripcion

# ==========================================
# 1. UI/UX CONFIG (NUEVO TAMAÑO DE TEXTO)
# ==========================================
st.set_page_config(page_title="Khay.pe - Auditoría", layout="wide", page_icon="https://admin.khay.pe/media/img/perfil.png")

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem !important; }
    [data-testid="stColumn"]:nth-child(1) {
        position: sticky; top: 1.5rem; align-self: flex-start;
        padding-right: 1rem; border-right: 1px solid #e0e0e0; z-index: 100;
    }
    
    /* MEJORA 2: Texto mucho más grande e interlineado para lectura fácil */
    .stTextArea textarea { 
        font-size: 1.35rem !important; 
        padding: 0.8rem !important; 
        line-height: 1.4 !important;
    }
    
    .stButton button { width: 100%; border-radius: 6px; font-weight: 600; padding: 0.2rem !important; }
    div[data-testid="stVerticalBlock"] > div { padding-bottom: 0.1rem !important; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# 2. LÓGICA DE BASE DE DATOS Y FLUJO RÁPIDO
# ==========================================
def aprobar_aviso_rapido():
    """MEJORA 4: Guarda al instante sin usar IA. Solo actualiza textos y pasa a estado 'list'"""
    ad_id = st.session_state.ad_actual['ad_id']
    items = st.session_state.ad_actual['items']
    
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM ad_items WHERE ad_id = %s", (ad_id,))
    
    for item in items:
        desc_final = st.session_state[f"desc_{item['id']}"]
        if not desc_final.strip(): continue

        # Insertamos con datos temporales, la IA los llenará después
        cur.execute("""
            INSERT INTO ad_items (id, ad_id, category, title, description_short, texto_sintetico, metadata, status)
            VALUES (%s, %s, %s, 'Por procesar...', %s, '', '{}', 'list')
        """, (item['id'], ad_id, item['category'], desc_final))
        
    conn.commit()
    cur.close()
    del st.session_state.ad_actual

def procesar_lote_ia():
    """MEJORA 4: Busca todo lo que esté en 'list', llama a OpenAI y lo pasa a 'public'"""
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, ad_id, category, description_short FROM ad_items WHERE status = 'list'")
    items_pendientes = cur.fetchall()
    
    if not items_pendientes:
        cur.close(); 
        return

    barra = st.progress(0, text="Iniciando procesamiento IA en lote...")
    total = len(items_pendientes)
    
    for i, row in enumerate(items_pendientes):
        item_id, ad_id, cat, desc_final = row
        barra.progress(i / total, text=f"Estructurando y vectorizando {i+1} de {total}...")
        
        # 1. Llamadas a la IA (Lo pesado)
        nuevos_datos = reconstruir_datos_desde_descripcion(desc_final, cat)
        
        obj_meta = None
        cat_lower = cat.lower()
        if cat_lower == "trabajos": obj_meta = nuevos_datos.metadata_trabajo
        elif cat_lower == "alquiler": obj_meta = nuevos_datos.metadata_alquiler
        elif cat_lower == "terrenos": obj_meta = nuevos_datos.metadata_terreno
        elif cat_lower == "inmuebles": obj_meta = nuevos_datos.metadata_inmueble
        else: obj_meta = nuevos_datos.metadata_otros
            
        nuevo_json = obj_meta.model_dump(exclude_none=True) if obj_meta else {}
        
        partes = []
        for k, v in nuevo_json.items():
            if v not in [None, "", [], {}]:
                val = ", ".join(v) if isinstance(v, list) else str(v)
                partes.append(f"{k.replace('_', ' ').capitalize()}: {val}")
        
        texto_sintetico = f"Categoría: {cat_lower}. Título: {nuevos_datos.titulo_oficial}. Detalles: {' | '.join(partes)}"
        vector = get_embedding(texto_sintetico)
        
        # 2. Actualizamos el registro y pasamos a 'public'
        cur.execute("""
            UPDATE ad_items 
            SET title = %s, texto_sintetico = %s, metadata = %s, embedding = %s, status = 'public'
            WHERE id = %s
        """, (nuevos_datos.titulo_oficial, texto_sintetico, json.dumps(nuevo_json), vector, item_id))
        
    conn.commit()
    cur.close()
    barra.progress(1.0, text="¡Lote procesado y publicado exitosamente!")

def cargar_nuevo_aviso():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT DISTINCT a.id, a.image_url, a.created_at 
        FROM ads a JOIN ad_items i ON a.id = i.ad_id
        WHERE i.status = 'new' ORDER BY a.created_at ASC LIMIT 1;
    """)
    ad_row = cur.fetchone()
    if not ad_row:
        cur.close(); st.session_state.ad_actual = None
        return
        
    ad_id, image_url, _ = ad_row
    cur.execute("SELECT id, category, title, description_short FROM ad_items WHERE ad_id = %s;", (ad_id,))
    
    items = []
    for row in cur.fetchall():
        items.append({"id": str(row[0]), "category": row[1], "title": row[2], "description_short": row[3]})
        
    cur.close(); 
    st.session_state.ad_actual = {"ad_id": ad_id, "image_url": image_url, "items": items}

def rechazar_aviso_completo():
    ad_id = st.session_state.ad_actual['ad_id']
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("UPDATE ad_items SET status = 'rejected' WHERE ad_id = %s", (ad_id,))
    conn.commit()
    cur.close(); 
    del st.session_state.ad_actual

def obtener_cantidad_estado(estado):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(DISTINCT ad_id) FROM ad_items WHERE status = %s", (estado,))
    conteo = cur.fetchone()[0]
    cur.close()
    return conteo

def obtener_items_list_count():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM ad_items WHERE status = 'list'")
    conteo = cur.fetchone()[0]
    cur.close()

    return conteo

# ==========================================
# 3. ATAJOS JS (CORREGIDO BUG DE GUARDADO SIN FOCUS)
# ==========================================
js_shortcuts = """
<script>
const doc = window.parent.document;
function focusFirst() {
    const textareas = doc.querySelectorAll('textarea');
    if (textareas.length > 0) {
        textareas[0].focus();
        textareas[0].select();
    }
}
setTimeout(focusFirst, 500);

doc.addEventListener('keydown', function(e) {
    const activeEl = doc.activeElement;
    const isTextarea = activeEl && activeEl.tagName === 'TEXTAREA';

    // Gatillo de Espacio
    if (e.key === ' ' && !isTextarea) {
        e.preventDefault();
        focusFirst();
    }

    // CORRECCIÓN: Forzar blur y pequeño retraso antes de guardar
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        
        // 1. Quitamos el focus para forzar a Streamlit a guardar el texto
        if (isTextarea) {
            activeEl.blur(); 
        }

        // 2. Buscamos el botón
        const buttons = doc.querySelectorAll('button');
        let btnAprobar = null;
        buttons.forEach(btn => { 
            if(btn.innerText.includes('Guardar Rápido')) {
                btnAprobar = btn; 
            }
        });

        // 3. Esperamos 150 milisegundos para que el texto viaje al servidor y luego damos clic
        if (btnAprobar) {
            setTimeout(() => {
                btnAprobar.click();
            }, 150);
        }
    }
    
    // Rechazar con [Ctrl + Delete]
    if (e.ctrlKey && e.key === 'Delete') {
        e.preventDefault();
        const buttons = doc.querySelectorAll('button');
        buttons.forEach(btn => { if(btn.innerText.includes('Rechazar')) btn.click(); });
    }
    
    // Agregar manual con [Ctrl + +]
    if (e.ctrlKey && e.key === '+') {
        e.preventDefault();
        const buttons = doc.querySelectorAll('button');
        buttons.forEach(btn => { if(btn.innerText.includes('Añadir')) btn.click(); });
    }
    
    // Navegación con flechas
    if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
        if (isTextarea) {
            const textareas = Array.from(doc.querySelectorAll('textarea'));
            const currentIndex = textareas.indexOf(activeEl);
            if (currentIndex !== -1) {
                let nextIndex = e.key === 'ArrowDown' ? currentIndex + 1 : currentIndex - 1;
                if (nextIndex >= 0 && nextIndex < textareas.length) {
                    e.preventDefault();
                    textareas[nextIndex].focus();
                    textareas[nextIndex].select();
                }
            }
        }
    }
});
</script>
"""
components.html(js_shortcuts, height=0, width=0)

# ==========================================
# 4. RENDERIZADO VISUAL Y BARRA LATERAL
# ==========================================

# Panel lateral para procesos en lote
with st.sidebar:
    st.image("https://admin.khay.pe/media/img/perfil.png", width=60)
    st.header("⚙️ Motor de Procesamiento")
    items_listos_ia = obtener_items_list_count()
    st.metric("Ítems en espera de IA (list)", items_listos_ia)
    
    if items_listos_ia > 0:
        if st.button("🚀 Iniciar Vectorización", type="primary"):
            procesar_lote_ia()
            st.rerun()
    else:
        st.caption("No hay datos pendientes para procesar.")

# Contenido principal
pendientes_count = obtener_cantidad_estado('new')
st.caption(f"📦 Avisos Nuevos: **{pendientes_count}** | ⌨️ **[Espacio]** Ir a texto | **[Enter]** Guardar rápido | **[Ctrl + Supr]** Rechazar")

if 'ad_actual' not in st.session_state:
    cargar_nuevo_aviso()

if not st.session_state.get('ad_actual'):
    st.success("🎉 ¡Felicidades! La bandeja de entrada está limpia.")
    if st.button("🔄 Buscar nuevos avisos"):
        cargar_nuevo_aviso()
        st.rerun()
else:
    ad_data = st.session_state.ad_actual
    
    col_izq, col_der = st.columns([1.2, 1.8])
    
    with col_izq:
        # MEJORA 3: Mostrar el ID del aviso padre
        st.subheader(f"🖼️ Aviso #{ad_data['ad_id']}")
        st.image(ad_data['image_url'], use_container_width=True)
        st.markdown("---")
        
        c_btn1, c_btn2 = st.columns(2)
        with c_btn1:
            if st.button("✅ Guardar Rápido (Enter)", type="primary"):
                aprobar_aviso_rapido()
                st.rerun()
        with c_btn2:
            if st.button("🗑️ Rechazar (Ctrl+Supr)"):
                rechazar_aviso_completo()
                st.rerun()
            
    with col_der:
        for i, item in enumerate(ad_data['items']):
            c_txt, c_del = st.columns([9, 1])
            
            with c_txt:
                st.text_area(
                    label=f"hidden_{item['id']}", 
                    value=item['description_short'], 
                    key=f"desc_{item['id']}", 
                    height=70, 
                    placeholder=f"Escribe la oferta para: {item['category'].upper()}",
                    label_visibility="collapsed"
                )
            with c_del:
                if st.button("❌", key=f"del_{item['id']}", help="Eliminar ítem"):
                    ad_data['items'] = [it for it in ad_data['items'] if it['id'] != item['id']]
                    st.rerun()
            
        if st.button("➕ Añadir ítem manualmente (Ctrl + +)"):
            ad_data['items'].append({
                "id": str(uuid.uuid4()), 
                "category": "trabajos",
                "title": "Nuevo",
                "description_short": ""
            })
            st.rerun()