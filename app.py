import copy
import streamlit as st
import pandas as pd
import plotly.express as px

from datos_mobiltec import obtener_datos_iniciales
from modelo_pmp import resolver_pmp
from modelo_mrp import resolver_mrp

st.set_page_config(
    page_title="ERP MOBILTEC S.A. - PMP & MRP",
    layout="wide",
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


st.title("MOBILTEC S.A. — Sistema ERP Básico (PMP + MRP)")

with st.sidebar:
    st.header("Control de Ejecución")
    if st.button("Ejecutar PMP → MRP", type="primary", use_container_width=True):
        ejecutar_secuencia(st.session_state.datos_erp)
    if st.button("Restablecer datos base", use_container_width=True):
        st.session_state.datos_erp = obtener_datos_iniciales()
        ejecutar_secuencia(st.session_state.datos_erp)

    st.divider()
    st.header("Filtros")
    datos_actuales = st.session_state.datos_erp
    todos_elementos = (
        datos_actuales["productos"]
        + datos_actuales["componentes"]
        + datos_actuales["materias_primas"]
    )
    elem_sel = st.multiselect(
        "Elementos",
        options=todos_elementos,
        default=todos_elementos,
    )
    periodos_sel = st.multiselect(
        "Periodos (Semanas)",
        options=datos_actuales["periodos"],
        default=datos_actuales["periodos"],
    )

if not elem_sel:
    elem_sel = todos_elementos
if not periodos_sel:
    periodos_sel = datos_actuales["periodos"]

res_pmp = st.session_state.resultado_pmp
res_mrp = st.session_state.resultado_mrp

if not res_pmp.get("factible"):
    st.error(res_pmp.get("mensaje", "El modelo PMP no es factible."))
if not res_mrp.get("factible"):
    st.warning(res_mrp.get("mensaje", "El modelo MRP no es factible."))

modulos = st.tabs([
    "Dashboard general",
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
        datos_d = st.session_state.datos_erp

        demanda_total = sum(
            datos_d["demanda"][p][idx]
            for p in datos_d["productos"]
            for idx, t in enumerate(datos_d["periodos"])
            if t in periodos_sel
        )
        prod_total = df_prod[df_prod["Periodo"].isin(periodos_sel)]["Unidades"].sum()
        cumplimiento = (100.0 * prod_total / demanda_total) if demanda_total > 0 else 0.0

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Costo Total PMP ($)", f"${res_pmp['costo_total_pmp']:,.2f}")
        c2.metric("Costo Inv. Comp. y MP ($)", f"${res_mrp['costo_inv_comp_mp']:,.2f}")
        c3.metric("Demanda / Prod. Total (u.)", f"{demanda_total:,.0f} / {prod_total:,.0f}")
        c4.metric("Cumplimiento Demanda", f"{cumplimiento:.1f}%")

        st.markdown("#### Costos del PMP Desagregados por Concepto")
        st.dataframe(res_pmp["df_costos"], use_container_width=True, hide_index=True)

        st.markdown("#### Utilización por Línea y Semana")
        df_lin_f = res_pmp["df_lineas"][res_pmp["df_lineas"]["Periodo"].isin(periodos_sel)]
        fig_util = px.bar(
            df_lin_f,
            x="Semana",
            y="Utilizacion_Pct",
            color="Linea",
            barmode="group",
            labels={"Utilizacion_Pct": "Utilización (%)"},
        )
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
    else:
        st.info("Ajusta los parámetros en 'Datos maestros' y haz clic en 'Ejecutar PMP → MRP'.")

with modulos[1]:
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

with modulos[2]:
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

        st.markdown("##### Detalle de Lotes, Horas y Costos de Producción")
        st.dataframe(df_p_f, use_container_width=True, hide_index=True)
    else:
        st.info("No hay plan de producción factible para mostrar.")

with modulos[3]:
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
            labels={"Inv_Final": "Inventario Final (u.)"},
        )
        st.plotly_chart(fig_i, use_container_width=True)
        st.dataframe(
            df_i_f[["Elemento", "Tipo", "Semana", "Inv_Final", "Costo_Inv"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No hay datos de inventario disponibles.")

with modulos[4]:
    st.subheader("MRP — Requerimientos, Órdenes de Fabricación y Recepciones")
    if res_mrp.get("factible"):
        df_m = res_mrp["df_mrp"]
        df_m_f = df_m[
            (df_m["Elemento"].isin(elem_sel)) & (df_m["Periodo"].isin(periodos_sel))
        ]
        st.dataframe(df_m_f, use_container_width=True, hide_index=True)
    else:
        st.info("No hay resultados del MRP disponibles.")

with modulos[5]:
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
    else:
        st.info("No hay órdenes de compra disponibles.")