import streamlit as st

st.set_page_config(
    page_title="Khay.pe - Admin", 
    page_icon="https://admin.khay.pe/media/img/perfil.png"
)

st.title("Bienvenido al Panel de Khay.pe")
st.markdown("""
Usa el menú lateral para navegar entre las distintas herramientas de administración:
* **🛡️ Auditoría:** Panel de revisión, corrección y vectorización de nuevos avisos.
* *(Más herramientas próximamente...)*
""")