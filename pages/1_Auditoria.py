import streamlit as st
import json
import uuid
import sys
import os
import datetime
from zoneinfo import ZoneInfo
import streamlit.components.v1 as components

# Añadir el directorio raíz al path para importar la carpeta CORE
root_path = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
if root_path not in sys.path:
    sys.path.insert(0, root_path)

from CORE.db import get_db_connection
from CORE.ai_services import get_embedding, reconstruir_datos_desde_descripcion

# ==========================================
# 1. UI/UX CONFIG
# ==========================================
st.set_page_config(page_title="Khay.pe - Explorador", layout="wide", page_icon="https://admin.khay.pe/media/img/perfil.png")

st.markdown("""
<style>
    .block-container { padding-top: 1.5rem !important; }
    [data-testid="stColumn"]:nth-child(1) {
        position: sticky; top: 1.5rem; align-self: flex-start;
        padding-right: 1rem; border-right: 1px solid #e0e0e0; z-index: 100;
    }
    .stTextArea textarea { 
        font-size: 1.35rem !important; 
        padding: 0.8rem !important; 
        line-height: 1.4 !important;
    }
    .stButton button { border-radius: 6px; font-weight: 600; padding: 0.2rem !important; }
</style>
""", unsafe_allow_html=True)

tz_lima = ZoneInfo("America/Lima")
hoy = datetime.datetime.now(tz_lima).date()

# Variables de sesión
if 'current_offset' not in st.session_state:
    st.session_state.current_offset = 0
if 'filtro_fecha' not in st.session_state:
    st.session_state.filtro_fecha = hoy

# ==========================================
# 2. LÓGICA DE BASE DE DATOS Y PAGINACIÓN
# ==========================================
def obtener_total_avisos_por_fecha(fecha):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT COUNT(*) 
        FROM ads 
        WHERE DATE(created_at AT TIME ZONE 'America/Lima') = %s;
    """, (fecha,))
    total = cur.fetchone()[0]
    cur.close()
    return total

def cargar_aviso_por_offset_y_fecha(offset, fecha):
    conn = get_db_connection()
    cur = conn.cursor()
    
    cur.execute("""
        SELECT id, image_url, created_at 
        FROM ads 
        WHERE DATE(created_at AT TIME ZONE 'America/Lima') = %s
        ORDER BY created_at DESC 
        LIMIT 1 OFFSET %s;
    """, (fecha, offset))
    
    ad_row = cur.fetchone()
    
    if not ad_row:
        cur.close()
        return None
        
    ad_id, image_url, created_at = ad_row
    
    cur.execute("SELECT id, category, title, description_short FROM ad_items WHERE ad_id = %s ORDER BY id;", (ad_id,))
    
    items = []
    for row in cur.fetchall():
        items.append({"id": str(row[0]), "category": row[1], "title": row[2], "description_short": row[3]})
        
    cur.close()
    
    return {
        "ad_id": ad_id, 
        "image_url": image_url, 
        "created_at": created_at,
        "items": items
    }

def actualizar_item_individual(item_id, ad_id, category, nueva_desc):
    conn = get_db_connection()
    cur = conn.cursor()
    
    nuevos_datos = reconstruir_datos_desde_descripcion(nueva_desc, category)
    
    obj_meta = None
    cat_lower = category.lower()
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
    
    cur.execute("SELECT id FROM ad_items WHERE id = %s", (item_id,))
    existe = cur.fetchone()
    
    if existe:
        cur.execute("""
            UPDATE ad_items 
            SET title = %s, description_short = %s, texto_sintetico = %s, metadata = %s, embedding = %s 
            WHERE id = %s
        """, (nuevos_datos.titulo_oficial, nueva_desc, texto_sintetico, json.dumps(nuevo_json), vector, item_id))
    else:
        cur.execute("""
            INSERT INTO ad_items (id, ad_id, category, title, description_short, texto_sintetico, metadata, embedding, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'public')
        """, (item_id, ad_id, cat_lower, nuevos_datos.titulo_oficial, nueva_desc, texto_sintetico, json.dumps(nuevo_json), vector))
        
    conn.commit()
    cur.close()

def eliminar_item_individual(item_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM ad_items WHERE id = %s", (item_id,))
    conn.commit()
    cur.close()

# EVENTOS DE NAVEGACIÓN
def ir_siguiente(): st.session_state.current_offset += 1
def ir_anterior(): 
    if st.session_state.current_offset > 0: st.session_state.current_offset -= 1
def saltar_a_aviso():
    st.session_state.current_offset = st.session_state.input_salto - 1

# ==========================================
# 3. ATAJOS JS AVANZADOS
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
    const isInputNumber = activeEl && activeEl.tagName === 'INPUT' && activeEl.type === 'number';

    if (isInputNumber) return;

    if (e.key === ' ' && !isTextarea) {
        e.preventDefault();
        focusFirst();
    }

    if (e.key === 'Enter' && !e.shiftKey && isTextarea) {
        e.preventDefault();
        activeEl.blur(); 
        
        let intentos = 0;
        let buscarBoton = setInterval(function() {
            const botones = Array.from(doc.querySelectorAll('button'));
            const btnGuardar = botones.find(b => b.innerText.includes('Guardar'));
            
            if (btnGuardar) {
                btnGuardar.click();
                clearInterval(buscarBoton);
            }
            
            intentos++;
            if (intentos > 20) clearInterval(buscarBoton); 
        }, 100);
    }

    if (!isTextarea) {
        if (e.key === 'Alt') {
            e.preventDefault();
            const btns = Array.from(doc.querySelectorAll('button'));
            const btnSig = btns.find(b => b.innerText.includes('Siguiente'));
            if(btnSig) btnSig.click();
        }
        if (e.key === 'Control') {
            e.preventDefault();
            const btns = Array.from(doc.querySelectorAll('button'));
            const btnAnt = btns.find(b => b.innerText.includes('Anterior'));
            if(btnAnt) btnAnt.click();
        }
    }
    
    if (isTextarea && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) {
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
});
</script>
"""
components.html(js_shortcuts, height=0, width=0)

# ==========================================
# 4. RENDERIZADO VISUAL
# ==========================================
total_avisos = obtener_total_avisos_por_fecha(st.session_state.filtro_fecha)

if st.session_state.current_offset >= total_avisos and total_avisos > 0:
    st.session_state.current_offset = total_avisos - 1

# HEADER MULTICOLUMNA
c_titulo, c_pag, c_fecha = st.columns([1.5, 1, 1])
with c_titulo:
    st.caption("🧭 **Explorador** | ⌨️ **[Espacio]** Editar | **[Enter]** Guardar | **[Control/Alt]** Navegar")
with c_pag:
    if total_avisos > 0:
        st.number_input(
            f"Ir a (1 - {total_avisos})", 
            min_value=1, 
            max_value=total_avisos, 
            value=st.session_state.current_offset + 1,
            key="input_salto",
            on_change=saltar_a_aviso
        )
with c_fecha:
    fecha_seleccionada = st.date_input("📅 Fecha", value=st.session_state.filtro_fecha)
    if fecha_seleccionada != st.session_state.filtro_fecha:
        st.session_state.filtro_fecha = fecha_seleccionada
        st.session_state.current_offset = 0 
        st.rerun()

ad_data = cargar_aviso_por_offset_y_fecha(st.session_state.current_offset, st.session_state.filtro_fecha)

if not ad_data:
    st.info(f"No se encontraron avisos para la fecha seleccionada.")
else:
    fecha_str = ad_data['created_at'].strftime("%d/%m/%Y %I:%M %p")
    
    col_izq, col_der = st.columns([1.2, 1.8])
    
    with col_izq:
        # CAMBIO: La imagen renderiza primero para alinearse perfectamente con el top de los inputs derechos
        st.image(ad_data['image_url'], use_container_width=True)
        st.markdown(f"#### 🖼️ Aviso #{ad_data['ad_id']} ( {st.session_state.current_offset + 1} de {total_avisos} )")
        st.markdown(f"**Ingresado:** {fecha_str}")
        st.markdown("---")
        
        c_ant, c_sig = st.columns(2)
        with c_ant:
            st.button("⬅️ Anterior", on_click=ir_anterior, disabled=(st.session_state.current_offset == 0), use_container_width=True)
        with c_sig:
            st.button("Siguiente ➡️", on_click=ir_siguiente, disabled=(st.session_state.current_offset >= total_avisos - 1), use_container_width=True)
            
    with col_der:
        st.markdown(f"#### 📋 Ofertas Detectadas ({len(ad_data['items'])})")
        
        for i, item in enumerate(ad_data['items']):
            c_txt, c_btn = st.columns([8.5, 1.5])
            
            with c_txt:
                desc_actual = st.text_area(
                    label=f"hidden_{item['id']}", 
                    value=item['description_short'], 
                    key=f"desc_{item['id']}", 
                    height=110, 
                    label_visibility="collapsed"
                )
            
            with c_btn:
                if desc_actual != item['description_short']:
                    if st.button("🔄 Guardar", key=f"upd_{item['id']}", type="primary", use_container_width=True):
                        with st.spinner("Actualizando..."):
                            actualizar_item_individual(item['id'], ad_data['ad_id'], item['category'], desc_actual)
                        st.toast("Ítem actualizado", icon="✅")
                        st.rerun()
                else:
                    if st.button("❌ Borrar", key=f"del_{item['id']}", use_container_width=True):
                        eliminar_item_individual(item['id'])
                        st.toast("Ítem eliminado", icon="🗑️")
                        st.rerun()
            
        st.markdown("---")
        if st.button("➕ Añadir oferta faltante"):
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("""
                INSERT INTO ad_items (id, ad_id, category, title, description_short, status)
                VALUES (%s, %s, 'trabajos', 'Nuevo (Editar)', '', 'public')
            """, (str(uuid.uuid4()), ad_data['ad_id']))
            conn.commit()
            cur.close()
            st.rerun()