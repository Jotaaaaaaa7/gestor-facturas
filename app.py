import streamlit as st
import json
from pathlib import Path
from pdf2image import convert_from_path
from datetime import datetime
import subprocess

# Configuración de la página
st.set_page_config(
    page_title="Gestor de Facturas",
    page_icon="📄",
    layout="wide"
)

# Rutas
CARPETA_FACTURAS = Path("data/output-facturas")
ARCHIVO_INDICE = CARPETA_FACTURAS / "indice_facturas.json"
# ARCHIVO_INDICE = CARPETA_FACTURAS / "indice_pruebas.json"

ruta_local_poppler = Path(__file__).parent / "poppler-25.12.0" / "Library" / "bin"

POPPLER_PATH = str(ruta_local_poppler) if ruta_local_poppler.exists() else None


@st.cache_data(ttl=60)  # Cachea por 60 segundos para detectar nuevas facturas
def cargar_indice() -> dict:
    """Carga el índice de facturas desde el archivo JSON."""
    if ARCHIVO_INDICE.exists():
        with open(ARCHIVO_INDICE, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {"facturas": [], "total_facturas": 0}


@st.cache_data
def obtener_meses_disponibles(facturas_json: str) -> list:
    """Obtiene lista de meses disponibles. Usa JSON string para cachear."""
    facturas = json.loads(facturas_json)
    meses = set()
    for f in facturas:
        try:
            fecha_factura = datetime.strptime(f['fecha'], "%d-%m-%Y")
            meses.add((fecha_factura.year, fecha_factura.month))
        except:
            pass

    meses_ordenados = sorted(list(meses), reverse=True)

    nombres_meses = {
        1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
        5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
        9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre"
    }

    resultado = []
    for año, mes in meses_ordenados:
        resultado.append((año, mes, f"{nombres_meses[mes]} {año}"))

    return resultado


@st.cache_data
def obtener_valores_unicos(facturas_json: str) -> tuple[list, list]:
    """Obtiene listas de valores únicos. Usa JSON string para cachear."""
    facturas = json.loads(facturas_json)
    albaranes = sorted(set(f['numero_albaran'] for f in facturas if f['numero_albaran']))
    clientes = sorted(set(f['cliente'] for f in facturas if f['cliente']))
    return albaranes, clientes


def filtrar_facturas(facturas: list, albaran: str, cliente: str, mes_seleccionado: tuple,
                     fecha_especifica: datetime = None, fecha_inicio: datetime = None,
                     fecha_fin: datetime = None, buscar_albaran_por_final: bool = False,
                     buscar_cliente_por_final: bool = False) -> list:
    """Filtra las facturas según los criterios de búsqueda."""
    resultados = facturas

    if albaran:
        if buscar_albaran_por_final:
            # Buscar albaranes que terminen con el texto ingresado
            resultados = [f for f in resultados if f['numero_albaran'].lower().endswith(albaran.lower())]
        else:
            # Búsqueda normal (contiene)
            resultados = [f for f in resultados if albaran.lower() in f['numero_albaran'].lower()]

    if cliente:
        if buscar_cliente_por_final:
            # Buscar clientes que terminen con el texto ingresado
            resultados = [f for f in resultados if f['cliente'].lower().endswith(cliente.lower())]
        else:
            # Búsqueda normal (contiene)
            resultados = [f for f in resultados if cliente.lower() in f['cliente'].lower()]

    if mes_seleccionado:
        año_sel, mes_sel = mes_seleccionado
        resultados_filtrados = []
        for f in resultados:
            try:
                fecha_factura = datetime.strptime(f['fecha'], "%d-%m-%Y")
                if fecha_factura.year == año_sel and fecha_factura.month == mes_sel:
                    resultados_filtrados.append(f)
            except:
                pass
        resultados = resultados_filtrados

    # Filtro por fecha específica
    if fecha_especifica:
        resultados_filtrados = []
        for f in resultados:
            try:
                fecha_factura = datetime.strptime(f['fecha'], "%d-%m-%Y")
                if fecha_factura.date() == fecha_especifica.date():
                    resultados_filtrados.append(f)
            except:
                pass
        resultados = resultados_filtrados

    # Filtro por rango de fechas
    if fecha_inicio and fecha_fin:
        resultados_filtrados = []
        for f in resultados:
            try:
                fecha_factura = datetime.strptime(f['fecha'], "%d-%m-%Y")
                if fecha_inicio.date() <= fecha_factura.date() <= fecha_fin.date():
                    resultados_filtrados.append(f)
            except:
                pass
        resultados = resultados_filtrados

    return resultados


def ordenar_facturas_por_fecha(facturas: list) -> list:
    """Ordena las facturas por fecha, de más reciente a más antigua."""
    def obtener_fecha(factura):
        try:
            return datetime.strptime(factura['fecha'], "%d-%m-%Y")
        except:
            return datetime.min

    return sorted(facturas, key=obtener_fecha, reverse=True)


@st.cache_data
def convertir_pdf_a_imagen(ruta_pdf_str: str) -> bytes:
    """Convierte un PDF a imagen y retorna los bytes. Cachea el resultado."""
    ruta_pdf = Path(ruta_pdf_str)
    if ruta_pdf.exists():
        paginas = convert_from_path(ruta_pdf, poppler_path=POPPLER_PATH, dpi=150)
        if paginas:
            # Convertir a bytes para cachear
            from io import BytesIO
            buffer = BytesIO()
            paginas[0].save(buffer, format='PNG')
            return buffer.getvalue()
    return None


def main():


    # Cargar datos (cacheado)
    indice = cargar_indice()
    facturas = indice.get("facturas", [])

    # if not facturas:
    #     st.warning("No hay facturas procesadas. Ejecuta primero `main.py` para procesar el PDF.")
    #     return

    # Convertir a JSON string para usar en funciones cacheadas
    facturas_json = json.dumps(facturas)


    # Obtener valores únicos (cacheado)
    albaranes, clientes = obtener_valores_unicos(facturas_json)
    meses_disponibles = obtener_meses_disponibles(facturas_json)

    # ==========================================
    # BOTÓN PARA PROCESAR NUEVOS PDFs
    # ==========================================
    st.sidebar.markdown("### ⚙️ Administración")
    if st.sidebar.button("🚀 Procesar Nuevos PDFs", type="primary", width="stretch"):
        with st.spinner("Procesando PDFs con Inteligencia Artificial..."):
            try:
                proceso = subprocess.run(
                    ["python", "main.py"],
                    capture_output=True,
                    text=True,
                    check=True
                )

                # AÑADIMOS ESTO: Un desplegable para ver exactamente qué hizo el script
                st.sidebar.success("✅ ¡Proceso finalizado!")
                with st.sidebar.expander("Ver log de ejecución (Click para abrir)", expanded=True):
                    st.text(proceso.stdout)  # Muestra los prints de main.py

                st.cache_data.clear()
                # st.rerun() # LO COMENTAMOS TEMPORALMENTE para que te dé tiempo a leer el log

            except subprocess.CalledProcessError as e:
                st.sidebar.error("❌ Hubo un error procesando los PDFs.")
                with st.sidebar.expander("Ver detalles del error", expanded=True):
                    st.text(e.stderr or e.stdout)

    st.sidebar.markdown("---")
    # ==========================================

    # Filtros (AQUÍ SIGUE TU CÓDIGO NORMAL)
    filtro_albaran = st.sidebar.selectbox(
        "Número de Albarán",
        options=[""] + albaranes,
        format_func=lambda x: "Todos" if x == "" else x,
        key="filtro_albaran"
    )

    # Checkbox para buscar por el final
    buscar_por_final = st.sidebar.checkbox(
        "Buscar por el final",
        value=True,
        help="Si está activado, busca albaranes que terminen con el texto. Si no, busca que contengan el texto.",
        key="buscar_por_final"
    )

    filtro_cliente = st.sidebar.selectbox(
        "Código de Cliente",
        options=[""] + clientes,
        format_func=lambda x: "Todos" if x == "" else x,
        key="filtro_cliente"
    )

    # Checkbox para buscar cliente por el final
    buscar_cliente_por_final = st.sidebar.checkbox(
        "Buscar por el final",
        value=True,
        help="Si está activado, busca clientes que terminen con el texto. Si no, busca que contengan el texto.",
        key="buscar_cliente_por_final"
    )

    # Filtros por fecha
    st.sidebar.markdown("---")

    tipo_filtro_fecha = st.sidebar.radio(
        "Filtrar por fecha 📅",
        options=["Mes", "Fecha", "Rango de fechas"],
        index=0,  # "Mes específico" por defecto
        key="tipo_filtro_fecha"
    )

    mes_seleccionado = None
    fecha_especifica = None
    fecha_inicio = None
    fecha_fin = None

    if tipo_filtro_fecha == "Mes":
        if meses_disponibles:
            opciones_meses = [("", "", "Selecciona un mes")] + meses_disponibles
            seleccion = st.sidebar.selectbox(
                "Selecciona un mes",
                options=opciones_meses,
                format_func=lambda x: x[2],
                key="filtro_mes"
            )
            if seleccion[0]:
                mes_seleccionado = (seleccion[0], seleccion[1])

    elif tipo_filtro_fecha == "Fecha":
        fecha_especifica = st.sidebar.date_input(
            "Selecciona una fecha",
            value=datetime.now(),
            key="fecha_especifica"
        )
        if isinstance(fecha_especifica, tuple):
            fecha_especifica = fecha_especifica[0] if fecha_especifica else None
        if fecha_especifica:
            fecha_especifica = datetime.combine(fecha_especifica, datetime.min.time())

    elif tipo_filtro_fecha == "Rango de fechas":
        col1, col2 = st.sidebar.columns(2)
        with col1:
            fecha_inicio = st.sidebar.date_input(
                "Fecha inicio",
                value=datetime.now().replace(day=1),
                key="fecha_inicio"
            )
        with col2:
            fecha_fin = st.sidebar.date_input(
                "Fecha fin",
                value=datetime.now(),
                key="fecha_fin"
            )

        if isinstance(fecha_inicio, tuple):
            fecha_inicio = fecha_inicio[0] if fecha_inicio else None
        if isinstance(fecha_fin, tuple):
            fecha_fin = fecha_fin[0] if fecha_fin else None

        if fecha_inicio:
            fecha_inicio = datetime.combine(fecha_inicio, datetime.min.time())
        if fecha_fin:
            fecha_fin = datetime.combine(fecha_fin, datetime.min.time())


    st.sidebar.markdown("---")
    st.sidebar.info(f"📊 Total de facturas: **{indice.get('total_facturas', 0)}**")

    # Filtrar y ordenar
    facturas_filtradas = filtrar_facturas(
        facturas,
        filtro_albaran,
        filtro_cliente,
        mes_seleccionado,
        fecha_especifica=fecha_especifica,
        fecha_inicio=fecha_inicio,
        fecha_fin=fecha_fin,
        buscar_albaran_por_final=buscar_por_final,
        buscar_cliente_por_final=buscar_cliente_por_final
    )
    facturas_filtradas = ordenar_facturas_por_fecha(facturas_filtradas)

    # Paginación
    FACTURAS_POR_PAGINA = 10
    total_facturas = len(facturas_filtradas)
    total_paginas = max(1, (total_facturas + FACTURAS_POR_PAGINA - 1) // FACTURAS_POR_PAGINA)

    if 'pagina_actual' not in st.session_state:
        st.session_state.pagina_actual = 1

    filtros_actuales = (
        filtro_albaran,
        buscar_por_final,
        filtro_cliente,
        buscar_cliente_por_final,
        mes_seleccionado,
        fecha_especifica,
        fecha_inicio,
        fecha_fin
    )
    if 'filtros_anteriores' not in st.session_state:
        st.session_state.filtros_anteriores = filtros_actuales
    elif st.session_state.filtros_anteriores != filtros_actuales:
        st.session_state.pagina_actual = 1
        st.session_state.filtros_anteriores = filtros_actuales


    if not facturas_filtradas:
        st.info("No se encontraron facturas con los filtros aplicados.")
        return

    # Calcular facturas de la página actual
    inicio = (st.session_state.pagina_actual - 1) * FACTURAS_POR_PAGINA
    fin = min(inicio + FACTURAS_POR_PAGINA, total_facturas)
    facturas_pagina_actual = facturas_filtradas[inicio:fin]

    # Calcular rango de páginas a mostrar (usado tanto arriba como abajo)
    if total_paginas <= 10:
        paginas_a_mostrar = list(range(1, total_paginas + 1))
    else:
        # Mostrar páginas alrededor de la actual
        inicio_rango = max(1, st.session_state.pagina_actual - 5)
        fin_rango = min(total_paginas, st.session_state.pagina_actual + 6)

        # Ajustar para siempre mostrar 12 páginas
        if fin_rango - inicio_rango < 9:
            if inicio_rango == 1:
                fin_rango = min(total_paginas, 10)
            else:
                inicio_rango = max(1, total_paginas - 9)

        paginas_a_mostrar = list(range(inicio_rango, fin_rango + 1))

    num_columnas = len(paginas_a_mostrar) + 2  # +2 para Anterior y Siguiente

    # Controles superiores con navegación por páginas
    if total_paginas > 1:
        # Mostrar información de página centrada
        st.markdown(f"<p style='text-align: center; margin-bottom: 10px;'>Página {st.session_state.pagina_actual} de {total_paginas} ----- Mostrando {inicio + 1}-{fin} de {total_facturas}</p>", unsafe_allow_html=True)

        # Navegación con botones centrados
        cols = st.columns(num_columnas)

        # Botón Anterior
        with cols[0]:
            if st.button("⬅️⬅️", disabled=(st.session_state.pagina_actual == 1), width="stretch"):
                st.session_state.pagina_actual -= 1
                st.rerun()

        # Botones de números de página
        for idx, num_pagina in enumerate(paginas_a_mostrar):
            with cols[idx + 1]:
                es_actual = num_pagina == st.session_state.pagina_actual
                tipo_boton = "primary" if es_actual else "secondary"
                if st.button(
                    str(num_pagina),
                    key=f"pagina_{num_pagina}_top",
                    type=tipo_boton,
                    disabled=es_actual,
                    width="stretch"
                ):
                    st.session_state.pagina_actual = num_pagina
                    st.rerun()

        # Botón Siguiente
        with cols[-1]:
            if st.button("➡️➡️", disabled=(st.session_state.pagina_actual == total_paginas), width="stretch"):
                st.session_state.pagina_actual += 1
                st.rerun()
        # st.markdown("---")


    # Mostrar facturas
    for i, factura in enumerate(facturas_pagina_actual):
        indice_global = inicio + i

        # Crear una fila con el título clickeable y el botón de descarga
        col_titulo, col_descarga = st.columns([9, 1])

        with col_titulo:
            # Usar botón como título expandible
            titulo = f"🧾 Albarán: {factura['numero_albaran']} --- Cliente: {factura['cliente']} --- Fecha: {factura['fecha']}"
            if st.button(titulo, key=f"titulo_{indice_global}", width="stretch", type="secondary"):
                # Toggle del estado de expansión
                if f"expandido_{indice_global}" not in st.session_state:
                    st.session_state[f"expandido_{indice_global}"] = True
                else:
                    st.session_state[f"expandido_{indice_global}"] = not st.session_state[f"expandido_{indice_global}"]

        with col_descarga:
            ruta_pdf = CARPETA_FACTURAS / factura['archivo']
            if ruta_pdf.exists():
                with open(ruta_pdf, "rb") as f:
                    st.download_button(
                        label="Descargar ⬇️",
                        data=f.read(),
                        file_name=factura['archivo'],
                        mime="application/pdf",
                        key=f"download_{indice_global}",
                        width="stretch"
                    )

        # Si solo hay 1 factura, expandirla automáticamente
        # Mostrar detalles si está expandido o si solo hay 1 factura filtrada
        esta_expandido = st.session_state.get(f"expandido_{indice_global}", False)
        if esta_expandido or total_facturas == 1:
            col1, col2 = st.columns([1, 2])

            with col1:
                st.markdown("**Detalles:**")
                st.write(f"📝 **Nº Albarán:** {factura['numero_albaran']}")
                st.write(f"👤 **Cliente:** {factura['cliente']}")
                st.write(f"📅 **Fecha:** {factura['fecha']}")
                st.write(f"📄 **Archivo:** {factura['archivo']}")

                # Botón de descarga en la columna de detalles
                st.markdown("")  # Espaciado
                ruta_pdf = CARPETA_FACTURAS / factura['archivo']
                if ruta_pdf.exists():
                    with open(ruta_pdf, "rb") as f:
                        st.download_button(
                            label="📥 Descargar PDF",
                            data=f.read(),
                            file_name=factura['archivo'],
                            mime="application/pdf",
                            key=f"download_expanded_{indice_global}",
                            width="stretch"
                        )

            with col2:
                st.markdown("**Vista previa:**")
                ruta_pdf = CARPETA_FACTURAS / factura['archivo']

                # Usar caché para la conversión de PDF
                imagen_bytes = convertir_pdf_a_imagen(str(ruta_pdf))
                if imagen_bytes:
                    st.image(imagen_bytes, width="stretch")
                else:
                    st.error(f"No se pudo cargar: {factura['archivo']}")


    # Controles inferiores con navegación por páginas
    if total_paginas > 1:

        # Navegación con botones centrados
        # st.markdown("---")
        cols_bottom = st.columns(num_columnas)



        # Botón Anterior
        with cols_bottom[0]:
            if st.button("⬅️⬅️", disabled=(st.session_state.pagina_actual == 1), key="prev_bottom", width="stretch"):
                st.session_state.pagina_actual -= 1
                st.rerun()

        # Botones de números de página
        for idx, num_pagina in enumerate(paginas_a_mostrar):
            with cols_bottom[idx + 1]:
                es_actual = num_pagina == st.session_state.pagina_actual
                tipo_boton = "primary" if es_actual else "secondary"
                if st.button(
                    str(num_pagina),
                    key=f"pagina_{num_pagina}_bottom",
                    type=tipo_boton,
                    disabled=es_actual,
                    width="stretch"
                ):
                    st.session_state.pagina_actual = num_pagina
                    st.rerun()

        # Botón Siguiente
        with cols_bottom[-1]:
            if st.button("➡️➡️", disabled=(st.session_state.pagina_actual == total_paginas), key="next_bottom", width="stretch"):
                st.session_state.pagina_actual += 1
                st.rerun()


if __name__ == "__main__":
    main()