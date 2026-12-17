import streamlit as st
import json
import os
import re
import reglas
import base64
import requests

st.set_page_config(page_title="Mesa de Asignaciones Teocraticas", page_icon="📝", layout="wide")

FICHERO_HERMANOS = "hermanos.json"
FICHERO_HISTORIAL = "historial_reuniones.json"
MESES_LISTA = ["ENERO", "FEBRERO", "MARZO", "ABRIL", "MAYO", "JUNIO", "JULIO", "AGOSTO", "SEPTIEMBRE", "OCTUBRE", "NOVIEMBRE", "DICIEMBRE"]

# --- CONFIGURACIÓN DE SECRETOS CONECTADOS A GITHUB ---
try:
    TOKEN_GH = st.secrets["GITHUB_TOKEN"]
    REPO_GH = st.secrets["GITHUB_REPO"]
    HEADERS_GH = {
        "Authorization": f"token {TOKEN_GH}",
        "Accept": "application/vnd.github.v3+json"
    }
except Exception:
    TOKEN_GH = None
    REPO_GH = None

# --- SINCRONIZADOR UNIVERSAL CON GITHUB ---
def descargar_fichero_github(nombre_fichero):
    if not TOKEN_GH or not REPO_GH:
        return None, None
    url = "https://" + ".".join(["api", "github", "com"]) + "/repos/" + REPO_GH + "/contents/" + nombre_fichero
    try:
        respuesta = requests.get(url, headers=HEADERS_GH, timeout=8)
        if respuesta.status_code == 200:
            info_json = respuesta.json()
            sha = info_json.get("sha")
            contenido_b64 = info_json.get("content", "")
            if contenido_b64:
                contenido_bytes = base64.b64decode(contenido_b64)
                return json.loads(contenido_bytes.decode("utf-8")), sha
            return {}, sha
    except Exception:
        pass
    return None, None

def subir_fichero_github(nombre_fichero, datos, mensaje_commit="Actualizando bitácora"):
    if not TOKEN_GH or not REPO_GH:
        st.error("❌ Faltan Secrets en Streamlit.")
        return False
    url = "https://" + ".".join(["api", "github", "com"]) + "/repos/" + REPO_GH + "/contents/" + nombre_fichero
    try:
        resp_get = requests.get(url, headers=HEADERS_GH, timeout=8)
        sha_existente = resp_get.json().get("sha") if resp_get.status_code == 200 else None
        contenido_str = json.dumps(datos, ensure_ascii=False, indent=4)
        contenido_b64 = base64.b64encode(contenido_str.encode("utf-8")).decode("utf-8")
        payload = {"message": mensaje_commit, "content": contenido_b64}
        if sha_existente:
            payload["sha"] = sha_existente
        respuesta = requests.put(url, headers=HEADERS_GH, json=payload, timeout=8)
        if respuesta.status_code not in (200, 201):
            st.error(f"❌ Detalle GitHub ({respuesta.status_code}): {respuesta.text}")
            return False
        return True
    except Exception as e:
        st.error(f"❌ Error de conexión: {e}")
        return False

def cargar_historial():
    datos_gh, _ = descargar_fichero_github(FICHERO_HISTORIAL)
    if datos_gh is not None:
        return datos_gh
    if os.path.exists(FICHERO_HISTORIAL):
        try:
            with open(FICHERO_HISTORIAL, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def guardar_historial(datos):
    with open(FICHERO_HISTORIAL, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=4)
    return subir_fichero_github(FICHERO_HISTORIAL, datos, "💾 Guardando historial de asignación")

def cargar_hermanos_iniciales():
    datos_gh, _ = descargar_fichero_github(FICHERO_HERMANOS)
    if datos_gh is not None:
        return datos_gh
    if os.path.exists(FICHERO_HERMANOS):
        try:
            with open(FICHERO_HERMANOS, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return [
        {"nombre": "Luis", "apellido": "Torres", "sexo": "Varón", "aptitudes": ["Tesoros", "Lectura", "Presidencia", "Oración", "Vida Cristiana", "Seamos Mejores Maestros"]},
        {"nombre": "Sergio", "apellido": "Venegas", "sexo": "Varón", "aptitudes": ["Tesoros", "Lectura", "Presidencia", "Oración", "Vida Cristiana", "Seamos Mejores Maestros"]},
        {"nombre": "Jonathan", "apellido": "Rojas", "sexo": "Varón", "aptitudes": ["Tesoros", "Lectura", "Presidencia", "Oración", "Vida Cristiana", "Seamos Mejores Maestros"]}
    ]

lista_hermanos = cargar_hermanos_iniciales()

def guardar_hermanos(lista):
    with open(FICHERO_HERMANOS, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=4)
    return subir_fichero_github(FICHERO_HERMANOS, lista, "👥 Sincronizando nómina de hermanos")

# --- RESUMEN DE PARTICIPACIÓN MENSUAL ---
def obtener_resumen_participacion(historial_datos, mes_objetivo):
    semanas = historial_datos.get(mes_objetivo, {})
    conteo = {}
    for sem_fecha, info_sem in semanas.items():
        asig = info_sem.get("asignados", {})
        hermanos_en_semana = set()
        for clave, valor in asig.items():
            if clave in ["c_apertura", "c_intermedia", "c_conclusion"]:
                continue
            nombre_limpio = re.sub(r"\s*\(Uso:\s*\d+\)", "", str(valor)).strip()
            if nombre_limpio and nombre_limpio != "Por asignar":
                hermanos_en_semana.add(nombre_limpio)
        for h_nom in hermanos_en_semana:
            if h_nom not in conteo:
                conteo[h_nom] = []
            conteo[h_nom].append(sem_fecha)
    return conteo

# --- PROCESADOR DE TEXTO JW.ORG ---
def procesar_texto_plano_reunion(texto_usuario):
    materias_detectadas = {}
    if not texto_usuario.strip():
        return "LECTURA BÍBLICA", "1", "121", "28", materias_detectadas
    texto_limpio_global = texto_usuario.replace("\r", "\n")
    texto_sano = re.sub(r"(\(\s*4\s*mins\s*\.?\)\s*|\b)Converse con su estudiante", r"\n7. Haga discípulos (4 mins.) Converse con su estudiante", texto_limpio_global)
    texto_sano = re.sub(r"El autocontrol nos ayuda a obedecer", r"\n8. El autocontrol nos ayuda a obedecer", texto_sano)
    texto_sano = re.sub(r"Logros de la organización", r"\n9. Logros de la organización", texto_sano)
    texto_sano = re.sub(r"Estudio bíblico de la congregación", r"\n10. Estudio bíblico de la congregación", texto_sano)
    lineas_crudas = texto_sano.split("\n")
    lineas = []
    for lc in lineas_crudas:
        txt_l = lc.strip()
        if not txt_l: continue
        if "PRUEBAS ARQUEOLÓGICAS" in txt_l.upper() or "RESPUESTA" in txt_l.upper() or "¿QUÉ PERLAS" in txt_l.upper():
            continue
        lineas.append(txt_l)
    lectura_cab = "LECTURA BÍBLICA"
    for l in lineas:
        l_up = l.upper()
        if re.search(r"\d+", l) and not re.match(r"^\s*\d+\.", l) and "CANCIÓN" not in l_up and "CANCION" not in l_up:
            if not any(excluir in l_up for excluir in ["MINS", "MIN.", "REUNIÓN", "PROGRAMA", "202", "DE"]):
                lectura_cab = l.strip()
                break
    canciones_encontradas = re.findall(r"(?:CANCIÓN|CANCION)\s*([0-9]+)", texto_sano.upper())
    c_apertura = canciones_encontradas[0] if len(canciones_encontradas) > 0 else "1"
    c_intermedia = canciones_encontradas[1] if len(canciones_encontradas) > 1 else "121"
    c_conclusion = canciones_encontradas[2] if len(canciones_encontradas) > 2 else (canciones_encontradas[-1] if len(canciones_encontradas) > 0 else "28")
    seccion_actual_texto = "Tesoros"
    ultimo_punto = None
    puntos_crudos = {}
    for linea in lineas:
        linea_up = linea.upper()
        if "SEAMOS MEJORES MAESTROS" in linea_up:
            seccion_actual_texto = "Maestros"
            continue
        elif "NUESTRA VIDA CRISTIANA" in linea_up:
            seccion_actual_texto = "Vida"
            continue
        elif "PALABRAS DE CONCLUSIÓN" in linea_up or "PALABRAS DE CONCLUSION" in linea_up:
            ultimo_punto = None
            continue
        match_punto = re.match(r"^\s*([1-9]|10)\.\s*(.*)", linea)
        if match_punto:
            ultimo_punto = match_punto.group(1)
            puntos_crudos[ultimo_punto] = {"lineas": [match_punto.group(2)], "seccion": seccion_actual_texto}
        else:
            if ultimo_punto and ultimo_punto in puntos_crudos:
                if "CANCIÓN" in linea_up or "CANCION" in linea_up: continue
                puntos_crudos[ultimo_punto]["lineas"].append(linea)
    for num_punto, info in puntos_crudos.items():
        texto_completo = " ".join(info["lineas"]).strip()
        match_mins = re.search(r"\(\s*(\d+\s*min[s]?\.?)\s*\)", texto_completo)
        seccion_filtrado = info["seccion"]
        if num_punto == "3" or "LECTURA DE LA BIBLIA" in texto_completo.upper(): seccion_filtrado = "Lectura"
        if match_mins:
            mins_str = match_mins.group(0)
            if info["seccion"] == "Tesoros" and num_punto in ["1", "2"]:
                pos_m = texto_completo.find(mins_str)
                titulo_final_t = texto_completo[:pos_m].strip()
                texto_formateado = f"<b>{titulo_final_t}</b><br/><font size=9 color='#4A5568'>{mins_str}</font>"
            else:
                titulo_limpio_con_ref = texto_completo.replace(mins_str, "").replace("  ", " ").strip()
                titulo_limpio_con_ref = titulo_limpio_con_ref.replace("7. Haga discípulos", "").strip()
                if info["seccion"] == "Vida":
                    pos_mins = texto_completo.find(mins_str)
                    texto_desde_mins = texto_completo[pos_mins:]
                    match_primer_punto = re.search(r"\.", texto_desde_mins)
                    if match_primer_punto:
                        pos_punto_real = pos_mins + match_primer_punto.start()
                        texto_completo = texto_completo[:pos_punto_real + 1].strip()
                        titulo_limpio_con_ref = texto_completo.replace(mins_str, "").replace("  ", " ").strip()
                texto_formateado = f"<b>{titulo_limpio_con_ref}</b><br/><font size=9 color='#4A5568'>{mins_str}</font>"
        else:
            texto_formateado = f"<b>{texto_completo}</b>"
        materias_detectadas[num_punto] = {"titulo": texto_formateado, "minutos": "5", "seccion": seccion_filtrado}
    return lectura_cab, c_apertura, c_intermedia, c_conclusion, materias_detectadas
# --- INTERFAZ DE PESTAÑAS ---
pestana_programa, pestana_visor, pestana_historial, pestana_hermanos = st.tabs([
    "🚀 Fabricador de Folletos", "📖 Visor de Folleto en Vivo", "📋 Historial Guardado", "👥 Gestión de Hermanos"
])

with pestana_programa:
    st.header("⚡ Generador Instantáneo de Folletos Oficiales")
    c_anio, c_mes, c_sem = st.columns([1, 1.5, 2])
    with c_anio:
        anio_seleccionado = st.selectbox("📆 Año:", ["2026", "2027", "2028"], index=1, key="sel_anio_global")
    with c_mes:
        mes_solo = st.selectbox("📅 Mes Activo:", MESES_LISTA, index=0, key="sel_mes_solo")
    with c_sem:
        semana_seleccionada = st.text_input("🗓️ Rango de la Semana (Ej: 4-10 de enero):", placeholder="Escriba la fecha de la semana aquí...", key="sel_sem_global")

    mes_seleccionado = f"{mes_solo} {anio_seleccionado}"
    historial_actual_para_conteo = cargar_historial()

    # Calculamos el mes anterior considerando el cambio de año
    idx_mes_actual = MESES_LISTA.index(mes_solo)
    if idx_mes_actual > 0:
        mes_anterior_nombre = f"{MESES_LISTA[idx_mes_actual - 1]} {anio_seleccionado}"
    else:
        mes_anterior_nombre = f"DICIEMBRE {int(anio_seleccionado) - 1}"
    
    resumen_mes_actual = obtener_resumen_participacion(historial_actual_para_conteo, mes_seleccionado)
    resumen_mes_anterior = obtener_resumen_participacion(historial_actual_para_conteo, mes_anterior_nombre)

    # --- 📊 MONITOR AMIGABLE CON BUSCADOR Y SEPARACIÓN POR GÉNERO ---
    with st.expander(f"📊 Monitor de Participación ({mes_seleccionado}) - Haz clic para abrir/cerrar", expanded=True):
        tab_disp, tab_asig, tab_ant = st.tabs([
            f"🟢 Disponibles sin turnos ({mes_solo})", 
            f"✅ Ya participaron ({len(resumen_mes_actual)})", 
            f"⏮️ Mes anterior ({mes_anterior_nombre})"
        ])

        with tab_disp:
            filtro_nombre = st.text_input("🔍 Buscar hermano/a disponible por nombre o apellido:", placeholder="Escribe aquí para filtrar...", key="buscador_disp")
            varones_disp = []
            mujeres_disp = []
            for h in lista_hermanos:
                nom_comp = f"{h.get('nombre', '')} {h.get('apellido', '')}".strip()
                if not nom_comp or nom_comp in resumen_mes_actual:
                    continue
                if filtro_nombre.strip() and filtro_nombre.strip().lower() not in nom_comp.lower():
                    continue
                if h.get("sexo", "Varón") == "Mujer":
                    mujeres_disp.append(nom_comp)
                else:
                    varones_disp.append(nom_comp)

            col_v, col_m = st.columns(2)
            with col_v:
                st.markdown(f"**👨 Varones disponibles ({len(varones_disp)}):**")
                st.write(", ".join(sorted(varones_disp)) if varones_disp else "Ninguno coincide con la búsqueda.")
            with col_m:
                st.markdown(f"**👩 Hermanas disponibles ({len(mujeres_disp)}):**")
                st.write(", ".join(sorted(mujeres_disp)) if mujeres_disp else "Ninguna coincide con la búsqueda.")

        with tab_asig:
            if resumen_mes_actual:
                tabla_act = [{"Hermano/a": h_nom, "Turnos": len(fechas), "Semanas asignadas": ", ".join(fechas)} for h_nom, fechas in sorted(resumen_mes_actual.items(), key=lambda x: len(x[1]), reverse=True)]
                st.dataframe(tabla_act, use_container_width=True, hide_index=True)
            else:
                st.info(f"Aún no hay asignaciones guardadas para {mes_seleccionado}.")

        with tab_ant:
            if resumen_mes_anterior:
                tabla_ant = [{"Hermano/a": h_nom, "Turnos": len(fechas), "Semanas asignadas": ", ".join(fechas)} for h_nom, fechas in sorted(resumen_mes_anterior.items(), key=lambda x: len(x[1]), reverse=True)]
                st.dataframe(tabla_ant, use_container_width=True, hide_index=True)
            else:
                st.info(f"Sin registros guardados en {mes_anterior_nombre}.")


    st.markdown("---")
    if "contenido_jw_caja_borrador" not in st.session_state: st.session_state["contenido_jw_caja_borrador"] = ""
    with st.form("bloque_limpiador_jw_luis", clear_on_submit=True):
        texto_jw_entrada = st.text_area("Pega aquí el texto completo copiado de JW.org:", value=st.session_state["contenido_jw_caja_borrador"], height=180, placeholder="Puntos de la reunión...", key="txt_jw_live")
        c_proc, c_limp_caja = st.columns(2)
        with c_proc: boton_armar_pdf = st.form_submit_button("⚙️ Procesar Datos para Asignación (Paso 1)", use_container_width=True)
        with c_limp_caja:
            btn_vaciar_caja_jw = st.form_submit_button("🗑️ BORRAR GUÍA Y MESA", use_container_width=True)
            if btn_vaciar_caja_jw:
                st.session_state["contenido_jw_caja_borrador"] = ""
                st.success("🧼 ¡Mesa de trabajo completamente limpia!")
                st.rerun()

    l_jw, c_apertura_live, c_intermedia_live, c_conclusion_live, materias_dinamicas = procesar_texto_plano_reunion(texto_jw_entrada)
    st.markdown("---")
    f_cab_clean = str(semana_seleccionada if semana_seleccionada else "14-20 de diciembre").strip()
    l_cab_clean = str(l_jw if texto_jw_entrada.strip() else f"LECTURA DE {mes_seleccionado}").strip()
    st.subheader(f"📅 Planificación de la Semana: {f_cab_clean}")
    st.info(f"📖 Texto Bíblico Extraído: **{l_cab_clean}**")

    with st.sidebar:
        st.header("⚙️ Control de Operación")
        coordinador_activo = st.selectbox("¿Quién está asignando hoy?", ["Sergio", "Jonathan", "Luis"], key="coord_act_live")

    st.markdown("### 🎚️ Asignar Privilegios para el Folleto PDF")
    col_p1, col_p2 = st.columns(2)
    with col_p1:
        opciones_presi = reglas.filtrar_ayudantes_inteligente("", lista_hermanos, "Presidencia", mes_seleccionado, historial_actual_para_conteo)
        nom_presi = [h.get("nombre", "").strip() for h in opciones_presi]
        if "Por asignar" not in nom_presi: nom_presi.insert(0, "Por asignar")
        presidente = st.selectbox("Presidente de la Reunión", nom_presi, key="p_presi_live")
    with col_p2:
        opciones_ora = reglas.filtrar_ayudantes_inteligente("", lista_hermanos, "Oración", mes_seleccionado, historial_actual_para_conteo)
        nom_ora = [h.get("nombre", "").strip() for h in opciones_ora]
        if "Por asignar" not in nom_ora: nom_ora.insert(0, "Por asignar")
        oracion_inicial = st.selectbox("Oración Inicial", nom_ora, key="p_ora_live")

    st.markdown("---")
    st.markdown("### 📝 Ajustar Temas de Intervenciones y Asignar Hermanos")
    asignados_en_vivo = {"presidente": presidente, "oracion_inicial": oracion_inicial, "c_apertura": c_apertura_live, "c_intermedia": c_intermedia_live, "c_conclusion": c_conclusion_live}
    historial_asig_semana = []
    presi_limpio = re.sub(r"\s*\(Uso:\s*\d+\)", "", presidente).strip()
    ora_limpia = re.sub(r"\s*\(Uso:\s*\d+\)", "", oracion_inicial).strip()
    if presi_limpio != "Por asignar": historial_asig_semana.append(presi_limpio)
    if ora_limpia != "Por asignar": historial_asig_semana.append(ora_limpia)
    for k in sorted(materias_dinamicas.keys(), key=lambda x: int(x) if x.isdigit() else 999):
        m = materias_dinamicas[k]
        tipo_seccion = m.get("seccion", "Tesoros")
        if tipo_seccion == "Maestros": emoji, color_sub = "🌾", "Seamos Mejores Maestros"
        elif tipo_seccion == "Vida": emoji, color_sub = "🐑", "Vida Cristiana"
        elif tipo_seccion == "Lectura": emoji, color_sub = "📖", "Lectura"
        else: emoji, color_sub = "💎", "Tesoros"
        titulo_bruto = str(m.get('titulo', ''))
        if titulo_bruto.startswith("[") and "']" in titulo_bruto:
            match_interno = re.search(r"['\"](.*?)['\"]", titulo_bruto)
            if match_interno: titulo_bruto = f"<b>{match_interno.group(1)}</b>"
        titulo_preview = re.sub(r"<[^>]*>", "", titulo_bruto).strip()
        st.markdown(f"**{emoji} Punto {k}**")
        texto_editado_usuario = st.text_input(f"Editar información del Punto {k}:", value=titulo_preview, key=f"live_text_input_edit_{k}")
        if texto_editado_usuario != titulo_preview:
            if "<br/>" in titulo_bruto:
                partes_brutas = titulo_bruto.split("<br/>")
                m["titulo"] = f"<b>{texto_editado_usuario}</b><br/>{partes_brutas[1] if len(partes_brutas)>1 else ''}"
            else: m["titulo"] = f"<b>{texto_editado_usuario}</b>"
        opciones_materia = reglas.filtrar_ayudantes_inteligente("", lista_hermanos, color_sub, mes_seleccionado, historial_actual_para_conteo)
        nombres_materia = [h.get("nombre", "").strip() for h in opciones_materia]
        if "Por asignar" not in nombres_materia: nombres_materia.insert(0, "Por asignar")
        c1, c2 = st.columns(2)
        with c1:
            st.selectbox(f"Asignado punto {k}", nombres_materia, key=f"live_t_{k}")
            titular = st.session_state[f"live_t_{k}"]
            asignados_en_vivo[f"p{k}_t"] = titular if titular != "Por asignar" else "Por asignar"
            titular_limpio = re.sub(r"\s*\(Uso:\s*\d+\)", "", titular).strip()
            if titular_limpio != "Por asignar" and titular_limpio in historial_asig_semana:
                st.warning(f"⚠️ ¡Atención! El hermano **{titular_limpio}** ya tiene otra intervención esta semana.")
            elif titular_limpio != "Por asignar": historial_asig_semana.append(titular_limpio)
        with c2:
            if tipo_seccion == "Maestros":
                opciones_ayudante = reglas.filtrar_ayudantes_inteligente(titular_limpio, lista_hermanos, "Seamos Mejores Maestros", mes_seleccionado, historial_actual_para_conteo)
                nombres_ayudante = [h.get("nombre", "").strip() for h in opciones_ayudante]
                if "Por asignar" not in nombres_ayudante: nombres_ayudante.insert(0, "Por asignar")
                st.selectbox(f"Ayudante punto {k}", nombres_ayudante, key=f"live_a_{k}")
                ayudante = st.session_state[f"live_a_{k}"]
                asignados_en_vivo[f"p{k}_a"] = ayudante if ayudante != "Por asignar" else "Por asignar"
                ayudante_limpio = re.sub(r"\s*\(Uso:\s*\d+\)", "", ayudante).strip()
                if ayudante_limpio != "Por asignar" and ayudante_limpio in historial_asig_semana:
                    st.warning(f"⚠️ ¡Atención! El ayudante **{ayudante_limpio}** ya participa en otra parte esta semana.")
                elif ayudante_limpio != "Por asignar": historial_asig_semana.append(ayudante_limpio)

    st.markdown("### 🖨️ Compilar y Guardar Permanencia (Paso 2)")
    col_g1, col_g2 = st.columns(2)
    with col_g1:
        btn_grabar_semana = st.button("💾 Guardar Semana e Inyectar Nombres", use_container_width=True, type="primary")
        if btn_grabar_semana:
            if not f_cab_clean or f_cab_clean == "Por definir": st.error("Por favor ingrese el rango de la semana.")
            else:
                historial_actual = cargar_historial()
                if mes_seleccionado not in historial_actual: historial_actual[mes_seleccionado] = {}
                historial_actual[mes_seleccionado][f_cab_clean] = {
                    "coordinador": coordinador_activo, "texto_cabecera_biblica": l_cab_clean,
                    "materias_guia_estructura": materias_dinamicas, "asignados": asignados_en_vivo
                }
                subido_ok = guardar_historial(historial_actual)
                try:
                    reglas.generar_pdf_estilo_oficial(l_cab_clean, f_cab_clean, materias_dinamicas, asignados_en_vivo)
                    if subido_ok:
                        st.success("✅ ¡Semana guardada en GitHub de forma permanente! El Monitor de Participación ya se actualizó.")
                    else:
                        st.warning("⚠️ El PDF se generó, pero no se pudo conectar con GitHub. Revisa tus Secrets.")
                except Exception as e: st.error(f"Fallo al generar PDF: {e}")
    with col_g2:
        btn_resetear_mesa = st.button("🗑️ Resetear / Limpiar Semana Actual", use_container_width=True)
        if btn_resetear_mesa: st.rerun()
    archivo_encontrado_fisco = "reunion_actual.pdf"
    if os.path.exists(archivo_encontrado_fisco):
        with open(archivo_encontrado_fisco, "rb") as pdf_file:
            st.download_button(label="🟣 Descargar Folleto Oficial en PDF", data=pdf_file.read(), file_name=f"Reunion_{mes_seleccionado}_{f_cab_clean.replace(' ', '_')}.pdf", mime="application/pdf", use_container_width=True)
# --- PESTAÑA VISOR DE GALA ---
with pestana_visor:
    st.markdown("<h2 style='text-align: center; color: #1A365D;'>📖 PREVISUALIZACIÓN DE GALA</h2>", unsafe_allow_html=True)
    historial_visor = cargar_historial()
    semanas_totales_mes = list(historial_visor.get(mes_seleccionado, {}).keys())
    if "indice_semana_visor" not in st.session_state: st.session_state["indice_semana_visor"] = 0
    if semanas_totales_mes:
        if st.session_state["indice_semana_visor"] >= len(semanas_totales_mes): st.session_state["indice_semana_visor"] = len(semanas_totales_mes) - 1
        semana_render_actual = semanas_totales_mes[st.session_state["indice_semana_visor"]]
        datos_semana_render = historial_visor[mes_seleccionado][semana_render_actual]
        asig_render = datos_semana_render.get("asignados", {})
        materias_visor_fijas = datos_semana_render.get("materias_guia_estructura", {})
        st.caption(f"✨ Viendo semana en bitácora ({st.session_state['indice_semana_visor'] + 1} de {len(semanas_totales_mes)})")
    else:
        semana_render_actual = f_cab_clean; asig_render = asignados_en_vivo; materias_visor_fijas = materias_dinamicas
        st.caption("⚡ Viendo la mesa de trabajo activa actual")
    p_presi = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig_render.get("presidente", "Por asignar")).strip()
    p_ora = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig_render.get("oracion_inicial", "Por asignar")).strip()
    c_ap = asig_render.get("c_apertura", "1"); c_int = asig_render.get("c_intermedia", "121"); c_con = asig_render.get("c_conclusion", "28")
    with st.container(border=True):
        st.markdown(f"<div style='text-align: center; border-bottom: 2px solid #1A365D; padding-bottom: 8px;'><h3 style='color: #1A365D; margin: 0; font-size: 20px;'>VIDA Y MINISTERIO CRISTIANOS</h3><p style='color: #4A5568; font-weight: bold; margin: 5px 0 0 0;'>📅 SEMANA: {semana_render_actual}</p></div>", unsafe_allow_html=True)
        st.markdown("<br/>", unsafe_allow_html=True)
        st.info(f"🎵 **CANCIÓN DE APERTURA:** {c_ap} &nbsp;|&nbsp; 👤 **PRESIDENTE:** {p_presi} &nbsp;|&nbsp; 🙏 **ORACIÓN:** {p_ora}")
        st.markdown("### 📜 Puntos del Programa:")
        puntos_guardados_para_bucle = {clave_asig[1:-2]: True for clave_asig in asig_render.keys() if clave_asig.startswith("p") and clave_asig.endswith("_t")}
        if not puntos_guardados_para_bucle: st.warning("💡 Por favor, guarde la semana en la primera pestaña para ver el listado aquí.")
        else:
            lista_ordenada_claves = sorted(puntos_guardados_para_bucle.keys(), key=lambda x: int(x) if x.isdigit() else 999)
            categorias_calculadas = {}
            for n_p in lista_ordenada_claves:
                ayudante_p = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig_render.get(f"p{n_p}_a", "")).strip()
                if materias_visor_fijas and n_p in materias_visor_fijas: categorias_calculadas[n_p] = materias_visor_fijas[n_p].get("seccion", "Tesoros")
                else:
                    if n_p == "3": categorias_calculadas[n_p] = "Lectura"
                    elif ayudante_p and ayudante_p != "Por asignar": categorias_calculadas[n_p] = "Maestros"
                    elif int(n_p) >= 8 if n_p.isdigit() else False: categorias_calculadas[n_p] = "Vida"
                    elif n_p in ["4", "5", "6", "7"]: categorias_calculadas[n_p] = "Maestros"
                    else: categorias_calculadas[n_p] = "Tesoros"
            ultimo_punto_maestros = [n_p for n_p in lista_ordenada_claves if categorias_calculadas[n_p] == "Maestros"]
            ultimo_punto_maestros = ultimo_punto_maestros[-1] if ultimo_punto_maestros else None
            for k in lista_ordenada_claves:
                titular_p = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig_render.get(f"p{k}_t", "Por asignar")).strip()
                ayudante_p = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig_render.get(f"p{k}_a", "")).strip()
                t_sec_real = categorias_calculadas[k]
                if materias_visor_fijas and k in materias_visor_fijas: tit_clean = re.sub(r"<[^>]*>", "", materias_visor_fijas[k].get("titulo", "")).strip()
                else:
                    if t_sec_real == "Lectura": tit_clean = "Lectura de la Biblia"
                    elif t_sec_real == "Maestros": tit_clean = "Asignación estudiantil con ayudante"
                    elif t_sec_real == "Vida": tit_clean = "Necesidades o punto de Nuestra Vida Cristiana"
                    else: tit_clean = "Tesoros de la Biblia"
                if t_sec_real == "Maestros": bg_color, border_col, emj, secc_nom = "#FEFCBF", "#D69E2E", "🌾", "Seamos Mejores Maestros"
                elif t_sec_real == "Vida": bg_color, border_col, emj, secc_nom = "#EBF8FF", "#2B6CB0", "🐑", "Nuestra Vida Cristiana"
                elif t_sec_real == "Lectura": bg_color, border_col, emj, secc_nom = "#E6FFFA", "#319795", "📖", "Lectura Bíblica"
                else: bg_color, border_col, emj, secc_nom = "#EDF2F7", "#4A5568", "💎", "Tesoros de la Biblia"
                franja_estilo = f"{emj} Intervención N° {k} ({secc_nom})"
                st.markdown(f"<div style='background-color: {bg_color}; padding: 10px; border-radius: 5px; border-left: 5px solid {border_col}; color: #2D3748; margin-bottom: 8px;'><b>{franja_estilo}</b><br/>📢 <b>Tema real:</b> {tit_clean}<br/>🎙️ <b>Asignado:</b> {titular_p}" + (f" &nbsp;|&nbsp; 👥 <b>Ayudante:</b> {ayudante_p}" if (ayudante_p and ayudante_p != "Por asignar") else "") + "</div>", unsafe_allow_html=True)
                if ultimo_punto_maestros and k == ultimo_punto_maestros: st.warning(f"🎵 **CANCIÓN INTERMEDIA:** {c_int} &nbsp;|&nbsp; 📋 Inicio de la Sección Vida Cristiana")
                elif not ultimo_punto_maestros and k == "3": st.warning(f"🎵 **CANCIÓN INTERMEDIA:** {c_int} &nbsp;|&nbsp; 📋 Inicio de la Sección Vida Cristiana")
        st.markdown("<br/>", unsafe_allow_html=True)
        st.success(f"🎵 **CANCIÓN DE CONCLUSIÓN:** {c_con} &nbsp;|&nbsp; ⏱️ **PALABRAS FINALES:** {p_presi}")
    st.markdown("---")
    c_nav1, c_nav2, c_nav3, c_nav4 = st.columns([1.5, 2, 2, 1.5])
    with c_nav2:
        if st.button("⬅️ Anterior", use_container_width=True, key="btn_hojear_izq_luis") and semanas_totales_mes:
            if st.session_state["indice_semana_visor"] > 0: st.session_state["indice_semana_visor"] -= 1; st.rerun()
            else: st.toast("📌 Primera semana registrada.")
    with c_nav3:
        if st.button("Siguiente ➡️", use_container_width=True, key="btn_hojear_der_luis") and semanas_totales_mes:
            if st.session_state["indice_semana_visor"] < len(semanas_totales_mes) - 1: st.session_state["indice_semana_visor"] += 1; st.rerun()
            else: st.toast("📌 Última semana registrada.")
    st.markdown("<br/>", unsafe_allow_html=True)
    if os.path.exists(archivo_encontrado_fisco):
        with open(archivo_encontrado_fisco, "rb") as f:
            st.download_button(label="🖨️ DESCARGAR FOLLETO (PDF)", data=f.read(), file_name=f"Folleto_Reunion_{mes_seleccionado}_{semana_render_actual.replace(' ', '_')}.pdf", mime="application/pdf", key="down_pdf_visor_final_Luis_style", use_container_width=True)
# --- PESTAÑA HISTORIAL ---
with pestana_historial:
    st.header("📋 Historial de Asignaciones Registradas en la Bitácora")
    historial_visual = cargar_historial()
    if historial_visual:
        st.subheader("🗑️ Control y Modificación del Historial")
        c_del_m, c_del_s = st.columns(2)
        with c_del_m: mes_a_borrar_sel = st.selectbox("Seleccione Mes para Revisión o Cambios:", list(historial_visual.keys()), key="mes_del_global_live_v3")
        with c_del_s:
            semanas_del_mes_seleccionado = list(historial_visual.get(mes_a_borrar_sel, {}).keys())
            semana_a_borrar_sel = st.selectbox("Seleccione la Semana que desea Modificar:", semanas_del_mes_seleccionado, key="sem_del_especifica_live_v3") if semanas_del_mes_seleccionado else None
        if semana_a_borrar_sel:
            c_btn_mod, c_btn_del = st.columns(2)
            with c_btn_mod:
                if st.button("✏️ Cargar Semana para Cambiar Nombres", use_container_width=True, type="primary", key="llave_final_boton_luis_v3"):
                    st.success("✨ ¡Módulo de cambios activo! Modifica al hermano en la primera pestaña y vuelve a presionar Guardar.")
            with c_btn_del:
                if st.button("❌ ELIMINAR ESTA SEMANA COMPLETAMENTE", use_container_width=True, key="btn_borrar_una_sem_v3"):
                    del historial_visual[mes_a_borrar_sel][semana_a_borrar_sel]
                    if not historial_visual[mes_a_borrar_sel]: del historial_visual[mes_a_borrar_sel]
                    guardar_historial(historial_visual); st.success(f"💥 ¡La semana '{semana_a_borrar_sel}' ha sido eliminada!"); st.rerun()
        st.markdown("---")
        if st.button("🚨 COMODÍN: VACIAR COMPLETA TODA LA BITÁCORA DEL HISTORIAL", use_container_width=True, key="btn_vaciar_todo_hist_v3"):
            guardar_historial({}); st.success("💥 ¡Bitácora vaciada!"); st.rerun()
        st.markdown("---")
        st.subheader("📜 Vista de Consulta Histórica")
        if historial_visual:
            mes_hist = st.selectbox("Seleccione el Mes a Consultar:", list(historial_visual.keys()), key="ver_mes_hist_v3")
            semanas_guardadas = historial_visual.get(mes_hist, {})
            if semanas_guardadas:
                for sem_key, info_sem in semanas_guardadas.items():
                    with st.expander(f"📆 Semana: {sem_key} (Armado por: {info_sem.get('coordinador', 'Luis')})"):
                        asig = info_sem.get("asignados", {})
                        st.markdown(f"**Presidente:** {re.sub(r'\s*\(Uso:\s*\d+\)', '', asig.get('presidente', 'Por asignar'))} | **Oración Inicial:** {re.sub(r'\s*\(Uso:\s*\d+\)', '', asig.get('oracion_inicial', 'Por asignar'))}")
                        st.markdown("---")
                        for llave_asig, persona in asig.items():
                            if llave_asig.startswith("p") and llave_asig.endswith("_t"):
                                num_p = llave_asig[1:-2]
                                persona_clean = re.sub(r"\s*\(Uso:\s*\d+\)", "", persona)
                                ayudante_nom = re.sub(r"\s*\(Uso:\s*\d+\)", "", asig.get(f"p{num_p}_a", ""))
                                if ayudante_nom and ayudante_nom != "Por asignar": st.write(f"• **Punto {num_p}:** {persona_clean} (Ayudante: {ayudante_nom})")
                                else: st.write(f"• **Punto {num_p}:** {persona_clean}")
            else: st.info("No hay semanas guardadas para este mes.")
    else: st.info("La bitácora de historial está vacía actualmente.")

# --- PESTAÑA GESTIÓN DE HERMANOS ---
with pestana_hermanos:
    st.header("👥 Control de la Nómina de la Congregación")
    col_add, col_del = st.columns(2)
    with col_add:
        st.subheader("➕ Agregar Nuevo Hermano/a")
        with st.form("form_alta_hermano_live_v3"):
            nuevo_nom = st.text_input("Nombre:"); nuevo_ape = st.text_input("Apellido:"); nuevo_sexo = st.selectbox("Sexo:", ["Varón", "Mujer"]); nuevas_apt = st.multiselect("Asignar Aptitudes:", ["Tesoros", "Lectura", "Seamos Mejores Maestros", "Presidencia", "Oración", "Vida Cristiana"])
            if st.form_submit_button("Añadir Publicador"):
                if nuevo_nom.strip() and nuevo_ape.strip():
                    lista_hermanos.append({"nombre": nuevo_nom.strip().title(), "apellido": nuevo_ape.strip().title(), "sexo": nuevo_sexo, "aptitudes": nuevas_apt})
                    guardar_hermanos(lista_hermanos); st.success(f"¡{nuevo_nom.strip().title()} añadido con éxito!"); st.rerun()
                else: st.error("Por favor ingresa Nombre y Apellido.")
    with col_del:
        st.subheader("❌ Dar de Baja Publicador")
        if lista_hermanos:
            nombres_baja = [f"{h.get('nombre', '')} {h.get('apellido', '')}".strip() for h in lista_hermanos]
            hermano_a_eliminar = st.selectbox("Seleccione quién se da de baja:", nombres_baja, key="baja_sel_live_v3")
            if st.button("Confirmar Eliminación Permanente", type="primary", key="btn_baja_live_v3"):
                lista_hermanos = [h for h in lista_hermanos if f"{h.get('nombre', '')} {h.get('apellido', '')}".strip() != hermano_a_eliminar]
                guardar_hermanos(lista_hermanos); st.warning(f"¡{hermano_a_eliminar} eliminado!"); st.rerun()
        else: st.info("La nómina se encuentra vacía actualmente.")
    st.markdown("---"); st.subheader("📜 Listado Completo de Hermanos Registrados")
    if lista_hermanos:
        st.table([{"Nombre Completo": f"{h.get('nombre', '')} {h.get('apellido', '')}".strip(), "Sexo": h.get("sexo", "Varón"), "Aptitudes": ", ".join(h.get("aptitudes", [])) if isinstance(h.get("aptitudes", []), list) else str(h.get("aptitudes", ""))} for h in lista_hermanos])
    else: st.info("No hay publicadores registrados.")
