import io
import re
import urllib.parse
import pandas as pd
import pdfplumber
import streamlit as st
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Table,
    TableStyle,
)

# Configuración principal de la interfaz
st.set_page_config(
    page_title="Auditoría Integral de Pólizas Contractuales",
    page_icon="🛡️",
    layout="wide",
)

st.markdown(
    "<h2 style='color: #1E3A8A;'>🛡️ Sistema de Auditoría Técnica: Contrato vs. Pólizas</h2>",
    unsafe_allow_html=True,
)
st.caption(
    "Verificación automatizada de garantías, coberturas, sublímites y generación de dictámenes"
)

# --- Manejo de Claves para Limpieza Real de Archivos ---
if "uploader_key" not in st.session_state:
    st.session_state.uploader_key = 0

if "modo_adicion" not in st.session_state:
    st.session_state.modo_adicion = False

# --- 1. CARGA DE DOCUMENTOS CON KEYS DINÁMICAS ---
col_c, col_p = st.columns(2)
with col_c:
    contrato_file = st.file_uploader(
        "📄 Cargar Contrato de Prestación de Servicios (PDF)",
        type=["pdf"],
        key=f"contrato_{st.session_state.uploader_key}",
    )
with col_p:
    poliza_files = st.file_uploader(
        "📜 Cargar Pólizas y Soportes de Pago (PDFs Múltiples)",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"polizas_{st.session_state.uploader_key}",
    )

# Cargador adicional si se requiere adjuntar documentos faltantes
archivos_adicionales = []
if st.session_state.modo_adicion:
    st.info(
        "💡 **Modo de Actualización Activo:** Adjunta a continuación el documento faltante o la póliza modificada por la aseguradora."
    )
    archivos_adicionales = st.file_uploader(
        "➕ Cargar Anexo / Póliza Modificada / Soporte Corregido (PDF)",
        type=["pdf"],
        accept_multiple_files=True,
        key=f"extra_{st.session_state.uploader_key}",
    )


# --- 2. FUNCIONES DE EXTRACCIÓN Y VALIDACIÓN DE NITS ---
def extraer_texto_pdf(pdf_file):
    texto = ""
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            texto += (page.extract_text() or "") + "\n"
    return texto


def extraer_nit(texto):
    patron = r"NIT[:\.\s]*(\d{3}[\.\s]?\d{3}[\.\s]?\d{3}-?\d?|\d{9,10})"
    match = re.search(patron, texto, re.IGNORECASE)
    if match:
        return (
            match.group(1)
            .replace(".", "")
            .replace("-", "")
            .replace(" ", "")[:9]
        )
    return None


def extraer_nits_contrato(texto_contrato):
    nit_contratante = None
    nit_contratista = None

    texto_inicio = "\n".join(texto_contrato.split("\n")[:80])

    if "800.142.245" in texto_inicio or "800142245" in texto_inicio:
        nit_contratante = "800142245"
    else:
        m_c = re.search(
            r"CONTRATANTE[^\n]*?NIT[^\n]*?(\d{3}[\.\s]?\d{3}[\.\s]?\d{3}-?\d?|\d{9,10})",
            texto_inicio,
            re.IGNORECASE,
        )
        if m_c:
            nit_contratante = (
                m_c.group(1)
                .replace(".", "")
                .replace("-", "")
                .replace(" ", "")[:9]
            )

    if "900.753.166" in texto_inicio or "900753166" in texto_inicio:
        nit_contratista = "900753166"
    else:
        m_ct = re.search(
            r"CONTRATISTA[^\n]*?NIT[^\n]*?(\d{3}[\.\s]?\d{3}[\.\s]?\d{3}-?\d?|\d{9,10})",
            texto_inicio,
            re.IGNORECASE,
        )
        if m_ct:
            nit_contratista = (
                m_ct.group(1)
                .replace(".", "")
                .replace("-", "")
                .replace(" ", "")[:9]
            )

    return nit_contratante, nit_contratista


def extraer_valor_contrato(texto_contrato):
    lineas = texto_contrato.split("\n")[:60]
    texto_inicio = "\n".join(lineas)
    patron = r"\$\s?(\d{1,3}(?:[.'\,]\d{3})+)"
    coincidencias = re.findall(patron, texto_inicio)
    valores = [
        int(c.replace(".", "").replace("'", "").replace(",", ""))
        for c in coincidencias
    ]
    return max(valores) if valores else 0


# --- 3. GENERADOR DE DICTAMEN EN PDF ---
def generar_pdf_dictamen(
    nombre_contrato, valor_base, estado, matriz, observaciones
):
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36,
    )
    story = []
    styles = getSampleStyleSheet()

    title_style = ParagraphStyle(
        "TitleStyle",
        parent=styles["Heading1"],
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#1E3A8A"),
        spaceAfter=10,
    )
    body_style = ParagraphStyle(
        "BodyStyle",
        parent=styles["Normal"],
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#333333"),
    )

    story.append(
        Paragraph("<b>INFORME DE AUDITORÍA TÉCNICA DE PÓLIZAS</b>", title_style)
    )
    story.append(
        HRFlowable(
            width="100%",
            thickness=1.5,
            color=colors.HexColor("#1E3A8A"),
            spaceAfter=15,
        )
    )

    datos_meta = [
        [
            Paragraph("<b>Documento Auditado:</b>", body_style),
            Paragraph(nombre_contrato, body_style),
        ],
        [
            Paragraph("<b>Valor Base Identificado:</b>", body_style),
            Paragraph(
                f"${valor_base:,.0f} COP" if valor_base else "N/A", body_style
            ),
        ],
        [
            Paragraph("<b>Estado del Dictamen:</b>", body_style),
            Paragraph(
                f"<font color='{'red' if 'OBSERVADO' in estado else 'green'}'><b>{estado}</b></font>",
                body_style,
            ),
        ],
    ]
    t_meta = Table(datos_meta, colWidths=[150, 390])
    t_meta.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("PADDING", (0, 0), (-1, -1), 6),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ]
        )
    )
    story.append(t_meta)
    story.append(Paragraph("<br/><br/>", body_style))

    story.append(
        Paragraph("<b>CUADRO COMPARATIVO DE VALIDACIÓN</b>", styles["Heading2"])
    )
    tabla_data = [
        [
            Paragraph("<b>Ramo</b>", body_style),
            Paragraph("<b>Parámetro / Cobertura</b>", body_style),
            Paragraph("<b>Expedido en Póliza</b>", body_style),
            Paragraph("<b>Estado</b>", body_style),
        ]
    ]

    for item in matriz:
        tabla_data.append(
            [
                Paragraph(item["Póliza / Ramo"], body_style),
                Paragraph(item["Cobertura / Parámetro"], body_style),
                Paragraph(item["Expedido en Póliza"], body_style),
                Paragraph(f"<b>{item['Estado']}</b>", body_style),
            ]
        )

    t_matriz = Table(tabla_data, colWidths=[90, 230, 160, 60])
    t_matriz.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E2E8F0")),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("PADDING", (0, 0), (-1, -1), 5),
                ("ALIGN", (3, 0), (3, -1), "CENTER"),
            ]
        )
    )
    story.append(t_matriz)
    story.append(Paragraph("<br/><br/>", body_style))

    story.append(
        Paragraph(
            "<b>OBSERVACIONES Y AJUSTES REQUERIDOS:</b>", styles["Heading3"]
        )
    )
    obs_p = observaciones.replace("\n", "<br/>")
    story.append(Paragraph(f"<i>{obs_p}</i>", body_style))

    doc.build(story)
    buffer.seek(0)
    return buffer


# --- 4. AUDITORÍA AUTOMÁTICA ---
if contrato_file and (poliza_files or archivos_adicionales):
    txt_contrato = extraer_texto_pdf(contrato_file)
    nit_contratante, nit_contratista = extraer_nits_contrato(txt_contrato)
    valor_base_contrato = extraer_valor_contrato(txt_contrato)

    txt_cumplimiento, txt_rce, txt_pagos = "", "", ""
    hay_cumplimiento, hay_rce, hay_soporte_pago = False, False, False
    pago_nit_valido = False

    todos_los_archivos = (poliza_files or []) + (archivos_adicionales or [])

    for f in todos_los_archivos:
        contenido = extraer_texto_pdf(f)
        u_contenido = contenido.upper()

        if any(
            kw in u_contenido
            for kw in [
                "PAGO EXITOSO",
                "COMPROBANTE",
                "RECIBO DE PAGO",
                "PSE",
                "CUS",
                "BOLETA DE RECAUDO",
                "VÁLIDO COMO RECIBO",
            ]
        ):
            txt_pagos += contenido + "\n"
            hay_soporte_pago = True
            nit_pago = extraer_nit(contenido)

            if nit_contratista:
                if nit_pago and (
                    nit_contratista in nit_pago or nit_pago in nit_contratista
                ):
                    pago_nit_valido = True
                elif nit_contratista in contenido.replace(".", "").replace(
                    "-", ""
                ):
                    pago_nit_valido = True

        if (
            "CUMPLIMIENTO" in u_contenido
            or "GARANTIA UNICA" in u_contenido
            or "GARANTÍA ÚNICA" in u_contenido
        ):
            txt_cumplimiento += contenido + "\n"
            hay_cumplimiento = True

        if (
            "RESPONSABILIDAD CIVIL" in u_contenido
            or "EXTRACONTRACTUAL" in u_contenido
            or "R.C.E." in u_contenido
        ):
            txt_rce += contenido + "\n"
            hay_rce = True

    st.markdown("---")
    st.subheader("📊 Cuadro Comparativo de Validación Técnica")

    matriz = []

    matriz.append(
        {
            "Póliza / Ramo": "General",
            "Cobertura / Parámetro": "Valor Base del Contrato",
            "Requerido en Contrato": (
                f"${valor_base_contrato:,.0f} COP"
                if valor_base_contrato
                else "Revisar Pág. 1"
            ),
            "Expedido en Póliza": "Base Detectada",
            "Estado": "✔️",
        }
    )

    if hay_soporte_pago and pago_nit_valido:
        estado_pago = "✔️"
        exp_pago = "Soporte Adjunto y NIT Coincidente"
    elif hay_soporte_pago and not pago_nit_valido:
        estado_pago = "❌"
        exp_pago = "Soporte Adjunto PERO NIT NO Coincide"
    else:
        estado_pago = "❌"
        exp_pago = "NO SE CARGÓ SOPORTE DE PAGO"

    matriz.append(
        {
            "Póliza / Ramo": "General",
            "Cobertura / Parámetro": "Soporte de Pago (Validación NIT)",
            "Requerido en Contrato": f"Comprobante NIT {nit_contratista if nit_contratista else 'Contratista'}",
            "Expedido en Póliza": exp_pago,
            "Estado": estado_pago,
        }
    )

    if hay_cumplimiento:
        cumpl_ok = (
            "CUMPLIMIENTO" in txt_cumplimiento.upper()
            or "CUMPLIMIENTO DEL CONTRATO" in txt_cumplimiento.upper()
        )
        salarios_ok = (
            "SALARIOS" in txt_cumplimiento.upper()
            or "PRESTACIONES" in txt_cumplimiento.upper()
        )
        calidad_ok = (
            "CALIDAD" in txt_cumplimiento.upper()
            or "CALIDAD DEL SERVICIO" in txt_cumplimiento.upper()
        )
        anticipo_ok = (
            "ANTICIPO" in txt_cumplimiento.upper()
            or "BUEN MANEJO" in txt_cumplimiento.upper()
        )

        matriz.append(
            {
                "Póliza / Ramo": "Cumplimiento",
                "Cobertura / Parámetro": "Amparo de Cumplimiento",
                "Requerido en Contrato": "15% - 20% del Valor",
                "Expedido en Póliza": (
                    "Amparo Expedido" if cumpl_ok else "No Detectado"
                ),
                "Estado": "✔️" if cumpl_ok else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "Cumplimiento",
                "Cobertura / Parámetro": "Pago de Salarios y Prestaciones",
                "Requerido en Contrato": "20% del Valor (+3 Años)",
                "Expedido en Póliza": (
                    "Amparo Expedido" if salarios_ok else "No Detectado"
                ),
                "Estado": "✔️" if salarios_ok else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "Cumplimiento",
                "Cobertura / Parámetro": "Calidad de Bienes / Servicios",
                "Requerido en Contrato": "15% - 20% del Valor",
                "Expedido en Póliza": (
                    "Amparo Expedido" if calidad_ok else "No Detectado"
                ),
                "Estado": "✔️" if calidad_ok else "❌",
            }
        )

        if "ANTICIPO" in txt_contrato.upper():
            matriz.append(
                {
                    "Póliza / Ramo": "Cumplimiento",
                    "Cobertura / Parámetro": "Buen Manejo del Anticipo",
                    "Requerido en Contrato": "100% del Valor del Anticipo",
                    "Expedido en Póliza": (
                        "Amparo Expedido" if anticipo_ok else "No Detectado"
                    ),
                    "Estado": "✔️" if anticipo_ok else "❌",
                }
            )
    else:
        matriz.append(
            {
                "Póliza / Ramo": "Cumplimiento",
                "Cobertura / Parámetro": "Póliza de Cumplimiento",
                "Requerido en Contrato": "Póliza Exigida",
                "Expedido en Póliza": "NO SE CARGÓ PÓLIZA DE CUMPLIMIENTO",
                "Estado": "❌",
            }
        )

    if hay_rce:
        beneficiario_rce_ok = (
            "UNICENTRO" in txt_rce.upper() or "800142245" in txt_rce
        )
        sub_medicos = "GASTOS MÉDICOS" in txt_rce.upper()
        sub_patronal = "PATRONAL" in txt_rce.upper()
        sub_contratistas = "CONTRATISTAS" in txt_rce.upper()
        sub_bienes = (
            "BIENES BAJO CUIDADO" in txt_rce.upper()
            or "TENENCIA" in txt_rce.upper()
        )

        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Asegurado Adicional / Beneficiario RCE",
                "Requerido en Contrato": "Entidad Contratante (Unicentro)",
                "Expedido en Póliza": (
                    "Registrado en Anexo/Carátula"
                    if beneficiario_rce_ok
                    else "No Figura Registrado"
                ),
                "Estado": "✔️" if beneficiario_rce_ok else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Sublímite Gastos Médicos",
                "Requerido en Contrato": "Requerido en Pliego",
                "Expedido en Póliza": (
                    "Identificado" if sub_medicos else "Faltante en Carátula"
                ),
                "Estado": "✔️" if sub_medicos else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Sublímite Responsabilidad Patronal",
                "Requerido en Contrato": "Requerido en Pliego",
                "Expedido en Póliza": (
                    "Identificado" if sub_patronal else "Faltante en Carátula"
                ),
                "Estado": "✔️" if sub_patronal else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Sublímite Contratistas / Subcontratistas",
                "Requerido en Contrato": "Requerido en Pliego",
                "Expedido en Póliza": (
                    "Identificado"
                    if sub_contratistas
                    else "Faltante en Carátula"
                ),
                "Estado": "✔️" if sub_contratistas else "❌",
            }
        )
        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Sublímite Bienes Bajo Cuidado",
                "Requerido en Contrato": "Requerido en Pliego",
                "Expedido en Póliza": (
                    "Identificado" if sub_bienes else "Faltante en Carátula"
                ),
                "Estado": "✔️" if sub_bienes else "❌",
            }
        )
    else:
        matriz.append(
            {
                "Póliza / Ramo": "RCE",
                "Cobertura / Parámetro": "Póliza de RCE",
                "Requerido en Contrato": "Póliza Exigida",
                "Expedido en Póliza": "NO SE CARGÓ PÓLIZA DE RCE",
                "Estado": "❌",
            }
        )

    df_matriz = pd.DataFrame(matriz)
    st.table(df_matriz)

    tiene_novedades = any(f["Estado"] == "❌" for f in matriz)

    st.markdown("---")
    st.subheader("📝 Dictamen Técnico y Observaciones")

    observaciones_sugeridas = []

    if not hay_soporte_pago:
        observaciones_sugeridas.append(
            "• FALTA SOPORTE DE PAGO: Adjuntar el comprobante de pago de primas bancario o PSE."
        )
    elif hay_soporte_pago and not pago_nit_valido:
        observaciones_sugeridas.append(
            f"• INCONSISTENCIA EN PAGOS: El NIT registrado en el soporte de pago no coincide con el NIT del contratista ({nit_contratista})."
        )

    if not hay_cumplimiento:
        observaciones_sugeridas.append(
            "• PÓLIZA FALTANTE: Cargar la Póliza de Cumplimiento a favor de Entidades Particulares."
        )

    if not hay_rce:
        observaciones_sugeridas.append(
            "• PÓLIZA FALTANTE: Cargar la Póliza de Responsabilidad Civil Extracontractual (RCE)."
        )
    else:
        if not beneficiario_rce_ok:
            observaciones_sugeridas.append(
                "• BENEFICIARIO RCE: Solicitar anexo aclaratorio ante la aseguradora para incluir explícitamente a la Entidad Contratante como Beneficiario Adicional."
            )
        if not (
            sub_medicos and sub_patronal and sub_contratistas and sub_bienes
        ):
            observaciones_sugeridas.append(
                "• SUBLÍMITES RCE: Expedir modificación en carátula registrando explícitamente los sublímites exigidos."
            )

    if tiene_novedades:
        estado_dictamen = "OBSERVADO / REQUIERE AJUSTES"
        prefix_archivo = "Dictamen_NOVEDAD"
        st.error(f"**Resultado:** {estado_dictamen}")
        obs_defecto = "\n".join(observaciones_sugeridas)
    else:
        estado_dictamen = "APROBADO (Cumple 100%)"
        prefix_archivo = "Dictamen_APROBADO"
        st.success(f"**Resultado:** {estado_dictamen}")
        obs_defecto = "Las pólizas de Cumplimiento, RCE y soportes de pago revisados cumplen al 100% con los requerimientos contractuales."

    obs_finales = st.text_area(
        "Detalle de observaciones ajustables:", value=obs_defecto, height=140
    )

    # --- 5. GENERACIÓN, DESCARGA Y NOTIFICACIÓN ---
    st.markdown("---")
    col_pdf, col_notif = st.columns(2)

    nombre_base_contrato = contrato_file.name.replace(".pdf", "")
    nombre_pdf_descarga = f"{prefix_archivo}_{nombre_base_contrato}.pdf"

    pdf_bytes = generar_pdf_dictamen(
        nombre_base_contrato,
        valor_base_contrato,
        estado_dictamen,
        matriz,
        obs_finales,
    )

    with col_pdf:
        st.subheader("📄 Descargar Dictamen Oficial en PDF")
        st.download_button(
            label=f"📥 Descargar PDF ({nombre_pdf_descarga})",
            data=pdf_bytes,
            file_name=nombre_pdf_descarga,
            mime="application/pdf",
        )

    with col_notif:
        st.subheader("📲 Notificar Dictamen")
        tel_wa = st.text_input("Número WhatsApp (ej: 573001234567):", value="57")
        email_dest = st.text_input(
            "Correo Electrónico Destino:",
            value="administrativo@collagedisenos.com",
        )

        cuerpo_notif = f"Hola, comparto el dictamen de revisión técnica para el contrato {contrato_file.name}:\n\n📌 ESTADO: {estado_dictamen}\n\n📝 OBSERVACIONES:\n{obs_finales}"

        wa_link = (
            f"https://wa.me/{tel_wa}?text={urllib.parse.quote(cuerpo_notif)}"
        )
        mail_link = f"mailto:{email_dest}?subject={urllib.parse.quote('Dictamen de Pólizas - ' + contrato_file.name)}&body={urllib.parse.quote(cuerpo_notif)}"

        cw, cm = st.columns(2)
        with cw:
            st.markdown(
                f'<a href="{wa_link}" target="_blank"><button style="background-color:#25D366;color:white;border:none;padding:12px;border-radius:6px;width:100%;font-weight:bold;cursor:pointer;">🟢 WhatsApp</button></a>',
                unsafe_allow_html=True,
            )
        with cm:
            st.markdown(
                f'<a href="{mail_link}"><button style="background-color:#0078D4;color:white;border:none;padding:12px;border-radius:6px;width:100%;font-weight:bold;cursor:pointer;">✉️ Correo</button></a>',
                unsafe_allow_html=True,
            )

    # --- 6. OPCIONES DE REINICIO / ACTUALIZACIÓN ---
    st.markdown("---")
    st.subheader("🔄 Opciones de Actualización y Reinicio")

    col_opt1, col_opt2 = st.columns(2)

    with col_opt1:
        if st.button(
            "📤 Subir documento faltante o modificado",
            use_container_width=True,
            type="primary",
        ):
            st.session_state.modo_adicion = True
            st.rerun()

    with col_opt2:
        if st.button(
            "🔄 Iniciar la consulta desde cero",
            use_container_width=True,
            type="secondary",
        ):
            # Incrementa la clave dinámica del cargador para borrar los PDFs
            st.session_state.uploader_key += 1
            st.session_state.modo_adicion = False
            st.rerun()