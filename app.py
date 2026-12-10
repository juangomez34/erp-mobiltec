import copy
from datetime import datetime
import streamlit as st
import pandas as pd
import plotly.express as px

from datos_mobiltec import obtener_datos_iniciales
from modelo_pmp import resolver_pmp
from modelo_mrp import resolver_mrp

# Paleta inspirada en UCUENCA (Azul marino institucional + franja ODS)
UC_AZUL_OSCURO = "#13294B"
UC_AZUL_MEDIO = "#1E4E79"
UC_CELESTE = "#00A8E8"
UC_DORADO = "#D99B26"
UC_ROJO = "#D62828"
UC_VERDE = "#2A9D5C"
UC_NARANJA = "#F47B20"
UC_MAGENTA = "#D81B7A"

PALETA_ODS = [
    UC_AZUL_OSCURO,
    UC_ROJO,
    UC_VERDE,
    UC_DORADO,
    UC_CELESTE,
    UC_NARANJA,
    UC_MAGENTA,
    UC_AZUL_MEDIO,
]

st.set_page_config(
    page_title="ERP MOBILTEC S.A. - PMP & MRP",
    page_icon="🎓",
    layout="wide",
)

st.markdown(
    f"""
    <style>
        .block-container {{
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
        }}
        .ods-strip {{
            height: 7px;
            width: 100%;
            border-radius: 999px;
            background: linear-gradient(
                90deg,
                #E5243B 0%, #E5243B 6%,
                #DDA63A 6%, #DDA63A 12%,
                #4C9F38 12%, #4C9F38 18%,
                #C5192D 18%, #C5192D 24%,
                #FF3A21 24%, #FF3A21 30%,
                #26BDE2 30%, #26BDE2 36%,
                #FCC30B 36%, #FCC30B 42%,
                #A21942 42%, #A21942 48%,
                #FD6925 48%, #FD6925 54%,
                #DD1367 54%, #DD1367 60%,
                #FD9D24 60%, #FD9D24 66%,
                #BF8B2E 66%, #BF8B2E 72%,
                #3F7E44 72%, #3F7E44 78%,
                #0A97D9 78%, #0A97D9 84%,
                #56C02B 84%, #56C02B 90%,
                #00689D 90%, #00689D 95%,
                #19486A 95%, #19486A 100%
            );
            margin-bottom: 0.85rem;
        }}
        .uc-header {{
            background: linear-gradient(120deg, {UC_AZUL_OSCURO} 0%, {UC_AZUL_MEDIO} 100%);
            color: #FFFFFF;
            padding: 1.2rem 1.4rem;
            border-radius: 0.85rem;
            border-left: 7px solid {UC_DORADO};
            margin-bottom: 1rem;
            box-shadow: 0 4px 14px rgba(19, 41, 75, 0.14);
        }}
        .uc-header h2 {{
            color: #FFFFFF !important;
            margin: 0 !important;
            font-weight: 800;
            letter-spacing: 0.2px;
        }}
        .uc-header p {{
            color: #E6EEF8 !important;
            margin: 0.3rem 0 0 0 !important;
            font-size: 0.96rem;
        }}
        .resumen-box {{
            background-color: rgba(19, 41, 75, 0.04);
            border: 1px solid rgba(19, 41, 75, 0.18);
            border-left: 5px solid {UC_AZUL_OSCURO};
            padding: 1.1rem 1.25rem;
            border-radius: 0.75rem;
            margin-bottom: 1rem;
        }}
        [data-testid="stMetric"] {{
            background-color: rgba(19, 41, 75, 0.04);
            border: 1px solid rgba(19, 41, 75, 0.16);
            border-top: 3px solid {UC_AZUL_OSCURO};
            padding: 0.85rem 1rem;
            border-radius: 0.7rem;
        }}
        [data-testid="stMetricLabel"] {{
            color: {UC_AZUL_OSCURO} !important;
            font-weight: 600;
        }}
        .stTabs [data-baseweb="tab"] {{
            font-weight: 600;
        }}
        .stTabs [aria-selected="true"] {{
            color: {UC_AZUL_OSCURO} !important;
            border-bottom-color: {UC_AZUL_OSCURO} !important;
        }}
    </style>
    """,
    unsafe_allow_html=True,
)

if "datos_erp" not in st.session_state:
    st.session_state.datos_erp = obtener_datos_iniciales()

if "resultado_pmp" not in st.session_state or "resultado_mrp" not in st.session_state:
    datos_init = obtener_datos_iniciales()
    pmp_init = resolver_pmp(datos_init)
    mrp_init = resolver_mrp(datos_init, pmp_init)
    st.session_state.resultado_pmp = pmp_init
    st.session_state.resultado_mrp = mrp_init


def ejecutar_secuencia(datos: dict):
    res_pmp = resolver_pmp(datos)
    res_mrp = resolver_mrp(datos, res_pmp)
    st.session_state.resultado_pmp = res_pmp
    st.session_state.resultado_mrp = res_mrp


def aplicar_escenario_rapido(modo: str):
    base = obtener_datos_iniciales()
    if modo == "pico_demanda":
        for p, lista in base.get("demanda", {}).items():
            base["demanda"][p] = [round(x * 1.20) for x in lista]
    elif modo == "mayor_seguridad":
        for p, val in base.get("inv_seguridad_pt", {}).items():
            base["inv_seguridad_pt"][p] = round(val * 1.50)
    st.session_state.datos_erp = base
    ejecutar_secuencia(base)


def descargar_csv(df: pd.DataFrame, nombre: str, clave: str):
    if df is not None and not df.empty:
        csv_bytes = df.to_csv(index=False).encode("utf-8-sig")
        st.download_button(
            label=f"⬇️ Descargar {nombre} (CSV)",
            data=csv_bytes,
            file_name=f"{nombre.lower().replace(' ', '_')}.csv",
            mime="text/csv",
            key=clave,
        )


def construir_resumen_ejecutivo(datos_d: dict, res_pmp: dict, res_mrp: dict, periodos_sel: list, elem_sel: list):
    df_prod = res_pmp["df_prod"]
    df_mrp = res_mrp["df_mrp"]
    df_lin = res_pmp["df_lineas"]
    df_comp = res_mrp.get("df_compras", pd.DataFrame())

    demanda_total = sum(
        datos_d["demanda"][p][idx]
        for p in datos_d["productos"]
        for idx, t in enumerate(datos_d["periodos"])
        if t in periodos_sel
    )
    df_prod_f = df_prod[df_prod["Periodo"].isin(periodos_sel)]
    prod_total = float(df_prod_f["Unidades"].sum()) if not df_prod_f.empty else 0.0
    cumplimiento = (100.0 * prod_total / demanda_total) if demanda_total > 0 else 0.0

    costo_pmp = float(res_pmp.get("costo_total_pmp", 0.0))
    costo_mrp = float(res_mrp.get("costo_inv_comp_mp", 0.0))
    costo_combinado = costo_pmp + costo_mrp

    df_lin_f = df_lin[df_lin["Periodo"].isin(periodos_sel)]
    util_prom = float(df_lin_f["Utilizacion_Pct"].mean()) if not df_lin_f.empty else 0.0
    if not df_lin_f.empty:
        idx_max = df_lin_f["Utilizacion_Pct"].idxmax()
        linea_pico = f"{df_lin_f.loc[idx_max, 'Linea']} ({df_lin_f.loc[idx_max, 'Semana']}: {df_lin_f.loc[idx_max, 'Utilizacion_Pct']:.1f}%)"
    else:
        linea_pico = "N/A"

    df_mrp_f = df_mrp[
        (df_mrp["Elemento"].isin(elem_sel)) & (df_mrp["Periodo"].isin(periodos_sel))
    ]
    alertas_inv = int((df_mrp_f["Inv_Final"] <= 0).sum()) if not df_mrp_f.empty else 0

    if df_comp is not None and not df_comp.empty and "Periodo_Emision" in df_comp.columns:
        df_comp_f = df_comp[df_comp["Periodo_Emision"].isin(periodos_sel)]
        num_ordenes_compra = int(len(df_comp_f))
    else:
        num_ordenes_compra = 0

    semanas_txt = ", ".join([f"S{t}" for t in periodos_sel])

    texto_md = f"""# Resumen Ejecutivo — ERP MOBILTEC S.A. (PMP + MRP)

- **Fecha de generación:** {datetime.now().strftime("%Y-%m-%d %H:%M")}
- **Horizonte analizado:** {semanas_txt}
- **Estado de modelos:** PMP Factible ({res_pmp.get("factible")}) | MRP Factible ({res_mrp.get("factible")})

## 1. Indicadores Clave de Desempeño (KPIs)
- **Costo Total PMP:** ${costo_pmp:,.2f}
- **Costo de Inventario (Componentes y MP - MRP):** ${costo_mrp:,.2f}
- **Costo Operativo Combinado (PMP + Inv. MRP):** ${costo_combinado:,.2f}
- **Demanda Total vs. Producción Planificada:** {demanda_total:,.0f} u. / {prod_total:,.0f} u.
- **Cumplimiento de Demanda:** {cumplimiento:.1f}%
- **Utilización Promedio de Líneas:** {util_prom:.1f}% (Mayor carga: {linea_pico})
- **Órdenes de Compra de MP Planificadas:** {num_ordenes_compra}
- **Registros con Inventario Final <= 0:** {alertas_inv}

## 2. Lectura Gerencial
El Plan Maestro de Producción (PMP) cubre el **{cumplimiento:.1f}%** de la demanda requerida en el periodo seleccionado con un costo total de **${costo_pmp:,.2f}**, mientras que la explosión de materiales (MRP) mantiene un costo de inventario de componentes y materias primas de **${costo_mrp:,.2f}**. Se recomienda vigilar especialmente las semanas de mayor utilización de línea (**{linea_pico}**) y revisar las órdenes de compra y niveles de inventario ante variaciones de demanda o tiempos de entrega.
"""

    return {
        "demanda_total": demanda_total,
        "prod_total": prod_total,
        "cumplimiento": cumplimiento,
        "costo_pmp": costo_pmp,
        "costo_mrp": costo_mrp,
        "costo_combinado": costo_combinado,
        "util_prom": util_prom,
        "linea_pico": linea_pico,
        "num_ordenes_compra": num_ordenes_compra,
        "alertas_inv": alertas_inv,
        "semanas_txt": semanas_txt,
        "texto_md": texto_md,
    }


st.markdown('<div class="ods-strip"></div>', unsafe_allow_html=True)
st.markdown(
    """
    <div class="uc-header">
        <h2>MOBILTEC S.A. — Sistema ERP Básico (PMP + MRP)</h2>
        <p>Planeación Maestra de Producción, Requerimiento de Materiales, Inventarios y Compras · Identidad UCUENCA</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("Control de Ejecución")
    if st.button("Ejecutar PMP → MRP", type="primary", use_container_width=True):
        ejecutar_secuencia(st.session_state.datos_erp)
    if st.button("Restablecer datos base", use_container_width=True):
        st.session_state.datos_erp = obtener_datos_iniciales()
        ejecutar_secuencia(st.session_state.datos_erp)

    st.markdown("**Escenarios rápidos**")
    col_e1, col_e2 = st.columns(2)
    with col_e1:
        if st.button("+20% Demanda", use_container_width=True):
            aplicar_escenario_rapido("pico_demanda")
    with col_e2:
        if st.button("+50% Seguridad", use_container_width=True):
            aplicar_escenario_rapido("mayor_seguridad")

    st.divider()
    st.header("Filtros")
    datos_actuales = st.session_state.datos_erp
    todos_elementos = (
        datos_actuales.get("productos", [])
        + datos_actuales.get("componentes", [])
        + datos_actuales.get("materias_primas", [])
    )
    elem_sel = st.multiselect(
        "Elementos",
        options=todos_elementos,
        default=todos_elementos,
    )
    periodos_sel = st.multiselect(
        "Periodos (Semanas)",
        options=datos_actuales.get("periodos", []),
        default=datos_actuales.get("periodos", []),
    )

if not elem_sel:
    elem_sel = todos_elementos
if not periodos_sel:
    periodos_sel = datos_actuales.get("periodos", [])

res_pmp = st.session_state.resultado_pmp
res_mrp = st.session_state.resultado_mrp

if not res_pmp.get("factible"):
    st.error(res_pmp.get("mensaje", "El modelo PMP no es factible."))
if not res_mrp.get("factible"):
    st.warning(res_mrp.get("mensaje", "El modelo MRP no es factible."))

modulos = st.tabs([
    "Dashboard general",
    "Resumen ejecutivo",
    "Datos maestros",
    "Producción",
    "Inventarios",
    "MRP",
    "Compras",
])

with modulos[0]:
    st.subheader("Dashboard General")
    if res_pmp.get("factible") and res_mrp.get("factible"):
        df_prod = res_pmp["df_prod"]
        df_mrp = res_mrp["df_mrp"]
        df_costos = res_pmp["df_costos"]
        datos_d = st.session_state.datos_erp
        resumen = construir_resumen_ejecutivo(datos_d, res_pmp, res_mrp, periodos_sel, elem_sel)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Costo Total PMP ($)", f"${resumen['costo_pmp']:,.2f}", delta=f"Inv. MRP: ${resumen['costo_mrp']:,.2f}", delta_color="off")
        c2.metric("Costo Inv. Comp. y MP ($)", f"${resumen['costo_mrp']:,.2f}")
        c3.metric("Demanda / Prod. Total (u.)", f"{resumen['demanda_total']:,.0f} / {resumen['prod_total']:,.0f}")
        c4.metric("Cumplimiento Demanda", f"{resumen['cumplimiento']:.1f}%", delta=f"{resumen['prod_total'] - resumen['demanda_total']:+,.0f} u.", delta_color="normal")

        st.markdown(
            f"""
            <div class="resumen-box">
                <strong>Resumen Ejecutivo ({resumen['semanas_txt']}):</strong>
                El PMP planifica <strong>{resumen['prod_total']:,.0f} u.</strong> frente a una demanda de
                <strong>{resumen['demanda_total']:,.0f} u.</strong> (<strong>{resumen['cumplimiento']:.1f}%</strong> de cumplimiento),
                con un costo PMP de <strong>${resumen['costo_pmp']:,.2f}</strong> y costo de inventario MRP de
                <strong>${resumen['costo_mrp']:,.2f}</strong>. La utilización promedio de líneas es de
                <strong>{resumen['util_prom']:.1f}%</strong>, destacando <strong>{resumen['linea_pico']}</strong>.
            </div>
            """,
            unsafe_allow_html=True,
        )

        if resumen["alertas_inv"] > 0:
            st.warning(
                f"Se detectaron {resumen['alertas_inv']} registros con inventario final <= 0 en el filtro actual. "
                "Revisa las pestañas 'Inventarios' y 'MRP'."
            )
        else:
            st.success("Sin quiebres (inventario final > 0) en los elementos y semanas seleccionados.")

        col_g1, col_g2 = st.columns([1.1, 1.4])
        with col_g1:
            st.markdown("#### Composición de Costos PMP")
            df_costos_sin_total = (
                df_costos[~df_costos.iloc[:, 0].astype(str).str.lower().str.contains("total")]
                if not df_costos.empty
                else df_costos
            )
            if not df_costos_sin_total.empty and len(df_costos_sin_total.columns) >= 2:
                col_concepto, col_monto = df_costos_sin_total.columns[0], df_costos_sin_total.columns[1]
                fig_costos = px.pie(
                    df_costos_sin_total,
                    names=col_concepto,
                    values=col_monto,
                    hole=0.45,
                    color_discrete_sequence=PALETA_ODS,
                )
                fig_costos.update_layout(margin=dict(t=20, b=20, l=10, r=10), height=320)
                st.plotly_chart(fig_costos, use_container_width=True)
            st.dataframe(df_costos, use_container_width=True, hide_index=True)

        with col_g2:
            st.markdown("#### Utilización por Línea y Semana")
            df_lin_f = res_pmp["df_lineas"][res_pmp["df_lineas"]["Periodo"].isin(periodos_sel)]
            fig_util = px.bar(
                df_lin_f,
                x="Semana",
                y="Utilizacion_Pct",
                color="Linea",
                barmode="group",
                text_auto=".0f",
                color_discrete_sequence=PALETA_ODS,
                labels={"Utilizacion_Pct": "Utilización (%)"},
            )
            fig_util.update_layout(margin=dict(t=20, b=20, l=10, r=10), height=320)
            st.plotly_chart(fig_util, use_container_width=True)
            st.dataframe(df_lin_f, use_container_width=True, hide_index=True)

        st.markdown("#### Inventario Final por Elemento y Periodo")
        df_inv_all = df_mrp[
            (df_mrp["Elemento"].isin(elem_sel)) & (df_mrp["Periodo"].isin(periodos_sel))
        ]
        piv_inv = df_inv_all.pivot_table(
            index="Elemento", columns="Semana", values="Inv_Final", aggfunc="sum", fill_value=0
        )
        st.dataframe(piv_inv, use_container_width=True)
        descargar_csv(piv_inv.reset_index(), "Resumen_Inventario_Final", "dl_dash_inv")
    else:
        st.info("Ajusta los parámetros en 'Datos maestros' y haz clic en 'Ejecutar PMP → MRP'.")

with modulos[1]:
    st.subheader("Resumen Ejecutivo")
    if res_pmp.get("factible") and res_mrp.get("factible"):
        datos_d = st.session_state.datos_erp
        resumen = construir_resumen_ejecutivo(datos_d, res_pmp, res_mrp, periodos_sel, elem_sel)

        m1, m2, m3 = st.columns(3)
        m1.metric("Costo Operativo Combinado ($)", f"${resumen['costo_combinado']:,.2f}")
        m2.metric("Utilización Promedio Líneas", f"{resumen['util_prom']:.1f}%")
        m3.metric("Órdenes de Compra MP", f"{resumen['num_ordenes_compra']}")

        st.markdown("#### Síntesis de Resultados")
        st.markdown(resumen["texto_md"])

        df_kpi_resumen = pd.DataFrame([
            {"Indicador": "Horizonte Analizado", "Valor": resumen["semanas_txt"]},
            {"Indicador": "Costo Total PMP ($)", "Valor": f"${resumen['costo_pmp']:,.2f}"},
            {"Indicador": "Costo Inventario Comp. y MP ($)", "Valor": f"${resumen['costo_mrp']:,.2f}"},
            {"Indicador": "Costo Combinado ($)", "Valor": f"${resumen['costo_combinado']:,.2f}"},
            {"Indicador": "Demanda Total (u.)", "Valor": f"{resumen['demanda_total']:,.0f}"},
            {"Indicador": "Producción Planificada Total (u.)", "Valor": f"{resumen['prod_total']:,.0f}"},
            {"Indicador": "Cumplimiento de Demanda (%)", "Valor": f"{resumen['cumplimiento']:.1f}%"},
            {"Indicador": "Utilización Promedio Líneas (%)", "Valor": f"{resumen['util_prom']:.1f}%"},
            {"Indicador": "Semana/Línea de Mayor Carga", "Valor": resumen["linea_pico"]},
            {"Indicador": "Órdenes de Compra MP", "Valor": str(resumen["num_ordenes_compra"])},
            {"Indicador": "Registros con Inv. Final <= 0", "Valor": str(resumen["alertas_inv"])},
        ])
        st.dataframe(df_kpi_resumen, use_container_width=True, hide_index=True)

        c_dl1, c_dl2 = st.columns(2)
        with c_dl1:
            st.download_button(
                label="⬇️ Descargar Resumen Ejecutivo (.md)",
                data=resumen["texto_md"].encode("utf-8"),
                file_name="resumen_ejecutivo_mobiltec.md",
                mime="text/markdown",
                key="dl_res_md",
            )
        with c_dl2:
            descargar_csv(df_kpi_resumen, "Resumen_Ejecutivo_KPIs", "dl_res_csv")
    else:
        st.info("No hay resultados factibles para generar el resumen ejecutivo.")

with modulos[2]:
    st.subheader("Datos Maestros")
    d_edit = copy.deepcopy(st.session_state.datos_erp)
    periodos_d = d_edit["periodos"]
    cols_sem = [f"S{t}" for t in periodos_d]

    st.markdown("##### Demanda Semanal de Productos Terminados (u.)")
    df_dem_in = pd.DataFrame(d_edit["demanda"], index=cols_sem).T
    df_dem_ed = st.data_editor(df_dem_in, key="ed_demanda", use_container_width=True)

    st.markdown("##### Paradas Planificadas (h/sem) y Costo de Activación ($/sem)")
    df_lin_in = pd.DataFrame({
        "Paradas_h": d_edit["paradas_h"],
        "Costo_Activacion": d_edit["costo_activacion"],
    })
    df_lin_ed = st.data_editor(df_lin_in, key="ed_lineas", use_container_width=True)

    col_pt, col_mat = st.columns(2)
    with col_pt:
        st.markdown("##### Parámetros Productos Terminados")
        df_pt_in = pd.DataFrame({
            "Inv_Inicial": d_edit["inv_inicial_pt"],
            "Costo_Inv": d_edit["costo_inv_pt"],
            "Tam_Lote": d_edit["lote_pt"],
            "Inv_Seguridad": d_edit["inv_seguridad_pt"],
        })
        df_pt_ed = st.data_editor(df_pt_in, key="ed_pt", use_container_width=True)
        cap_alm_ed = st.number_input(
            "Capacidad máxima almacenamiento PT (u.)",
            min_value=0.0,
            value=float(d_edit["cap_almacen_pt"]),
            step=10.0,
        )

    with col_mat:
        st.markdown("##### Parámetros Componentes y Materias Primas")
        df_mat_in = pd.DataFrame({
            "Inv_Inicial": d_edit["inv_inicial_mat"],
            "Tam_Lote": d_edit["lote_mat"],
            "Lead_Time_Sem": d_edit["lead_time_mat"],
            "Costo_Inv": d_edit["costo_inv_mat"],
        })
        df_mat_ed = st.data_editor(df_mat_in, key="ed_mat", use_container_width=True)

    st.markdown("##### Matriz BOM (Unidades de hijo en fila por 1 unidad de padre en columna)")
    todos_elem_bom = d_edit["productos"] + d_edit["componentes"] + d_edit["materias_primas"]
    padres_bom = d_edit["productos"] + d_edit["componentes"]
    bom_actual = d_edit.get("bom", {})
    df_bom_in = pd.DataFrame(
        {
            j: [float(bom_actual.get(j, {}).get(i, 0.0)) for i in todos_elem_bom]
            for j in padres_bom
        },
        index=todos_elem_bom,
    )
    df_bom_ed = st.data_editor(df_bom_in, key="ed_bom", use_container_width=True)

    st.markdown("##### Recepciones Programadas (u.)")
    df_rec_in = pd.DataFrame(d_edit["recepciones_prog"], index=cols_sem).T
    df_rec_ed = st.data_editor(df_rec_in, key="ed_rec", use_container_width=True)

    if st.button("Guardar Cambios y Recalcular PMP → MRP", type="primary"):
        for p in d_edit["productos"]:
            d_edit["demanda"][p] = [float(df_dem_ed.loc[p, c]) for c in cols_sem]
            d_edit["inv_inicial_pt"][p] = float(df_pt_ed.loc[p, "Inv_Inicial"])
            d_edit["costo_inv_pt"][p] = float(df_pt_ed.loc[p, "Costo_Inv"])
            d_edit["lote_pt"][p] = max(1, int(round(float(df_pt_ed.loc[p, "Tam_Lote"]))))
            d_edit["inv_seguridad_pt"][p] = float(df_pt_ed.loc[p, "Inv_Seguridad"])

        for l in d_edit["lineas"]:
            d_edit["paradas_h"][l] = float(df_lin_ed.loc[l, "Paradas_h"])
            d_edit["costo_activacion"][l] = float(df_lin_ed.loc[l, "Costo_Activacion"])

        d_edit["cap_almacen_pt"] = float(cap_alm_ed)

        for elem in d_edit["componentes"] + d_edit["materias_primas"]:
            d_edit["inv_inicial_mat"][elem] = float(df_mat_ed.loc[elem, "Inv_Inicial"])
            d_edit["lote_mat"][elem] = max(1, int(round(float(df_mat_ed.loc[elem, "Tam_Lote"]))))
            d_edit["lead_time_mat"][elem] = max(0, int(round(float(df_mat_ed.loc[elem, "Lead_Time_Sem"]))))
            d_edit["costo_inv_mat"][elem] = float(df_mat_ed.loc[elem, "Costo_Inv"])
            d_edit["recepciones_prog"][elem] = [float(df_rec_ed.loc[elem, c]) for c in cols_sem]

        bom_nuevo = {}
        for j in padres_bom:
            bom_nuevo[j] = {
                i: float(df_bom_ed.loc[i, j]) for i in todos_elem_bom
            }
        d_edit["bom"] = bom_nuevo

        st.session_state.datos_erp = d_edit
        ejecutar_secuencia(d_edit)
        st.rerun()

with modulos[3]:
    st.subheader("Producción (Plan Maestro - PMP)")
    if res_pmp.get("factible"):
        df_p = res_pmp["df_prod"]
        prods_f = [e for e in elem_sel if e in st.session_state.datos_erp["productos"]]
        if not prods_f:
            prods_f = st.session_state.datos_erp["productos"]
        df_p_f = df_p[(df_p["Producto"].isin(prods_f)) & (df_p["Periodo"].isin(periodos_sel))]

        piv_p = df_p_f.pivot_table(
            index=["Linea", "Producto"],
            columns="Semana",
            values="Unidades",
            aggfunc="sum",
            fill_value=0,
        )
        st.markdown("##### Unidades Planificadas por Línea, Producto y Semana")
        st.dataframe(piv_p, use_container_width=True)

        if not piv_p.empty:
            st.markdown("##### Mapa de Calor de Producción (u.)")
            fig_hm = px.imshow(
                piv_p,
                text_auto=True,
                aspect="auto",
                color_continuous_scale=[[0.0, "#F0F6FC"], [0.5, UC_CELESTE], [1.0, UC_AZUL_OSCURO]],
                labels=dict(x="Semana", y="Línea / Producto", color="Unidades"),
            )
            fig_hm.update_layout(margin=dict(t=20, b=20, l=10, r=10), height=300)
            st.plotly_chart(fig_hm, use_container_width=True)

        st.markdown("##### Detalle de Lotes, Horas y Costos de Producción")
        st.dataframe(df_p_f, use_container_width=True, hide_index=True)
        descargar_csv(df_p_f, "Plan_Maestro_Produccion_PMP", "dl_pmp")
    else:
        st.info("No hay plan de producción factible para mostrar.")

with modulos[4]:
    st.subheader("Inventarios por Periodo")
    if res_mrp.get("factible"):
        df_i = res_mrp["df_mrp"]
        df_i_f = df_i[
            (df_i["Elemento"].isin(elem_sel)) & (df_i["Periodo"].isin(periodos_sel))
        ]
        fig_i = px.line(
            df_i_f,
            x="Semana",
            y="Inv_Final",
            color="Elemento",
            markers=True,
            color_discrete_sequence=PALETA_ODS,
            labels={"Inv_Final": "Inventario Final (u.)"},
        )
        st.plotly_chart(fig_i, use_container_width=True)
        st.dataframe(
            df_i_f[["Elemento", "Tipo", "Semana", "Inv_Final", "Costo_Inv"]],
            use_container_width=True,
            hide_index=True,
        )
        descargar_csv(df_i_f, "Inventarios_Por_Periodo", "dl_inv")
    else:
        st.info("No hay datos de inventario disponibles.")

with modulos[5]:
    st.subheader("MRP — Requerimientos, Órdenes de Fabricación y Recepciones")
    if res_mrp.get("factible"):
        df_m = res_mrp["df_mrp"]
        df_m_f = df_m[
            (df_m["Elemento"].isin(elem_sel)) & (df_m["Periodo"].isin(periodos_sel))
        ]
        st.dataframe(df_m_f, use_container_width=True, hide_index=True)
        descargar_csv(df_m_f, "Detalle_MRP", "dl_mrp")
    else:
        st.info("No hay resultados del MRP disponibles.")

with modulos[6]:
    st.subheader("Compras — Materias Primas (M1 y M2)")
    if res_mrp.get("factible"):
        df_c = res_mrp["df_compras"]
        mps_f = [e for e in elem_sel if e in st.session_state.datos_erp["materias_primas"]]
        if mps_f and not df_c.empty:
            df_c_f = df_c[
                (df_c["Materia_Prima"].isin(mps_f))
                & (df_c["Periodo_Emision"].isin(periodos_sel))
            ]
        else:
            df_c_f = df_c
        if df_c_f.empty:
            st.info("No se requieren nuevas órdenes de compra para el filtro seleccionado.")
        else:
            st.dataframe(df_c_f, use_container_width=True, hide_index=True)
            descargar_csv(df_c_f, "Ordenes_Compra_MP", "dl_compras")
    else:
        st.info("No hay órdenes de compra disponibles.")