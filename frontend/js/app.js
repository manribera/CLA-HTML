import { api } from "./api.js";

const loginView = document.querySelector("#login-view");
const appView = document.querySelector("#app-view");
const loginForm = document.querySelector("#login-form");
const usuarioSelect = document.querySelector("#usuario");
const claveInput = document.querySelector("#clave");
const loginButton = document.querySelector("#login-button");
const loginMessage = document.querySelector("#login-message");
const moduleContent = document.querySelector("#module-content");
const pageTitle = document.querySelector("#page-title");
let usuarioActual = null;
let analisisActual = null;
let catalogoDelegaciones = [];

const titulos = {
  inicio: "Inicio",
  propuestas: "Propuestas",
  mejoras: "Mejorar propuesta",
  documentos: "Documentos",
  administracion: "Administración",
};

function escapar(valor = "") {
  return String(valor).replace(/[&<>'"]/g, (c) => ({"&":"&amp;","<":"&lt;",">":"&gt;","'":"&#39;",'"':"&quot;"}[c]));
}

async function cargarUsuarios() {
  try {
    const data = await api.usuarios();
    usuarioSelect.innerHTML = '<option value="">Seleccione su usuario</option>';
    data.usuarios.forEach((usuario) => {
      const option = document.createElement("option");
      option.value = usuario.nombre;
      option.textContent = usuario.nombre;
      usuarioSelect.appendChild(option);
    });
  } catch (error) {
    usuarioSelect.innerHTML = '<option value="">No se pudieron cargar los usuarios</option>';
    loginMessage.textContent = error.message;
  }
}

function mostrarAplicacion(usuario) {
  usuarioActual = usuario;
  loginView.classList.add("hidden");
  appView.classList.remove("hidden");
  document.querySelector("#user-name").textContent = usuario.nombre;
  document.querySelector("#user-cargo").textContent = usuario.cargo || "";
  document.querySelector("#user-role").textContent = `Rol: ${usuario.rol}`;
  document.querySelectorAll(".admin-only").forEach((el) => el.classList.toggle("hidden", usuario.rol !== "ADMINISTRADOR"));
  abrirModulo("inicio");
}

function mostrarLogin() {
  usuarioActual = null;
  appView.classList.add("hidden");
  loginView.classList.remove("hidden");
  claveInput.value = "";
}

async function renderInicio() {
  moduleContent.innerHTML = `
    <div class="hero"><h3>Gestión de Propuestas de Líneas de Acción</h3><p>Carga, validación, control documental y generación de documentos de líneas de acción territoriales.</p></div>
    <div class="metrics">
      <article class="metric"><span>Hojas principales</span><strong id="m-hojas">—</strong></article>
      <article class="metric"><span>Líneas</span><strong id="m-lineas">—</strong></article>
      <article class="metric"><span>Acciones</span><strong id="m-acciones">—</strong></article>
      <article class="metric"><span>Indicadores</span><strong id="m-indicadores">—</strong></article>
    </div>`;
  try {
    const resumen = await api.resumen();
    Object.entries(resumen).forEach(([key, value]) => { const el = document.querySelector(`#m-${key}`); if (el) el.textContent = value; });
  } catch (_) {}
}

function mensajesAnalisis(resultado) {
  const grupos = [
    ["informacion", "info"],
    ["advertencias", "warning"],
    ["errores", "error"],
  ];
  return grupos.flatMap(([campo, clase]) => (resultado[campo] || []).map((m) => `<div class="notice ${clase}">${escapar(m)}</div>`)).join("");
}

function vistaPrevia(resultado) {
  return (resultado.lineas || []).map((linea, i) => {
    const acciones = linea.__ACCIONES__ || [];
    const indicadores = linea.__INDICADORES__ || [];
    return `<details class="preview-line"><summary>Línea ${i + 1}: ${escapar(linea.PROBLEMATICA_PRIORIZADA || "Sin problemática")}</summary>
      <div class="preview-body">
        <p><b>Hoja de origen:</b> ${escapar(linea.HOJA_ORIGEN || "No identificada")}</p>
        <p><b>Problemática priorizada:</b> ${escapar(linea.PROBLEMATICA_PRIORIZADA || "No identificada")}</p>
        <p><b>Problemáticas relacionadas:</b> ${escapar(linea.PROBLEMATICAS_RELACIONADAS || "No registradas")}</p>
        <p><b>Línea de acción:</b> ${escapar(linea.LINEA_ACCION || "No identificada")}</p>
        <h4>Acciones e indicadores</h4>
        ${acciones.map((a, j) => {
          const asociados = indicadores.filter((ind) => (ind.ID_ACCION || ind.ID_ACCION_TEMPORAL) === (a.ID_ACCION || a.ID_ACCION_TEMPORAL));
          return `<article class="action-card"><h5>Acción estratégica ${j + 1}</h5><p>${escapar(a.ACCION_ESTRATEGICA || "Sin descripción")}</p><div class="two-cols"><p><b>Líder:</b><br>${escapar(a.LIDER_ESTRATEGICO || a.RESPONSABLE || "No identificado")}</p><p><b>Co-gestores:</b><br>${escapar(a.COGESTORES || "No identificados")}</p></div>${asociados.map((ind, k) => `<div class="indicator"><b>Indicador ${k + 1}:</b> ${escapar(ind.INDICADOR || "")}<br><b>Meta:</b> ${escapar(ind.META || "")}<br><b>Documentación de respaldo:</b> ${escapar(ind.FUENTE_VERIFICACION || "")}</div>`).join("")}</article>`;
        }).join("") || '<div class="notice warning">No se detectaron acciones estratégicas.</div>'}
      </div></details>`;
  }).join("");
}

async function renderPropuestas() {
  analisisActual = null;
  moduleContent.innerHTML = `
    <section class="module-card">
      <h3>Nueva propuesta</h3>
      <p class="muted">Cargue el archivo Excel, revise la vista previa y guárdelo únicamente cuando el análisis sea correcto.</p>
      <div class="upload-row"><input id="excel-file" type="file" accept=".xlsx"><button id="analyze-button" class="primary-action">Analizar Excel</button></div>
      <div id="proposal-message"></div>
    </section>
    <section id="analysis-section"></section>`;

  try {
    const data = await api.delegaciones();
    catalogoDelegaciones = data.delegaciones || [];
  } catch (error) {
    document.querySelector("#proposal-message").innerHTML = `<div class="notice error">${escapar(error.message)}</div>`;
  }

  document.querySelector("#analyze-button").addEventListener("click", analizarExcel);
}

async function analizarExcel() {
  const input = document.querySelector("#excel-file");
  const button = document.querySelector("#analyze-button");
  const message = document.querySelector("#proposal-message");
  const section = document.querySelector("#analysis-section");
  if (!input.files[0]) { message.innerHTML = '<div class="notice warning">Seleccione un archivo Excel.</div>'; return; }

  button.disabled = true;
  button.textContent = "Analizando...";
  message.innerHTML = "";
  section.innerHTML = "";
  try {
    const data = await api.analizarPropuesta(input.files[0]);
    analisisActual = data;
    const r = data.resultado;
    section.innerHTML = `
      <section class="module-card">
        <h3>Resultado del análisis</h3>
        <div class="metrics compact">
          <article class="metric"><span>Hojas analizadas</span><strong>${r.resumen?.hojas_analizadas ?? 0}</strong></article>
          <article class="metric"><span>Líneas detectadas</span><strong>${r.resumen?.lineas ?? 0}</strong></article>
          <article class="metric"><span>Acciones detectadas</span><strong>${r.resumen?.acciones ?? 0}</strong></article>
          <article class="metric"><span>Indicadores detectados</span><strong>${r.resumen?.indicadores ?? 0}</strong></article>
        </div>
        ${mensajesAnalisis(r)}
        <div class="preview-list">${vistaPrevia(r)}</div>
      </section>
      ${r.ok ? formularioGuardado() : '<div class="notice warning">El archivo todavía no está listo para guardarse.</div>'}`;
    if (r.ok) conectarFormularioGuardado();
  } catch (error) {
    message.innerHTML = `<div class="notice error">${escapar(error.message)}</div>`;
  } finally {
    button.disabled = false;
    button.textContent = "Analizar Excel";
  }
}

function formularioGuardado() {
  const opciones = catalogoDelegaciones.map((d) => `<option value="${escapar(d.delegacion)}">${escapar(d.delegacion)}</option>`).join("");
  return `<section class="module-card">
    <h3>Datos generales de la propuesta</h3>
    <label for="delegacion-propuesta">Delegación Policial</label>
    <select id="delegacion-propuesta"><option value="">Seleccione la delegación</option>${opciones}</select>
    <div class="two-cols status-fields"><div><span>Dirección Regional</span><strong id="region-propuesta">—</strong></div><div><span>Bloque</span><strong id="bloque-propuesta">—</strong></div></div>
    <h4>Condición de la propuesta</h4>
    <label class="radio-row"><input type="radio" name="condicion" value="revision" checked> Requiere revisión posterior</label>
    <label class="radio-row"><input type="radio" name="condicion" value="validada"> Validada en el sitio sin observaciones</label>
    <div id="condition-help" class="notice info">La propuesta quedará disponible para generar el PDF editable de revisión.</div>
    <button id="save-proposal" class="primary-action full">Guardar propuesta en SIGESS</button>
    <div id="save-message"></div>
  </section>`;
}

function conectarFormularioGuardado() {
  const select = document.querySelector("#delegacion-propuesta");
  select.addEventListener("change", () => {
    const d = catalogoDelegaciones.find((x) => x.delegacion === select.value);
    document.querySelector("#region-propuesta").textContent = d?.region || "—";
    document.querySelector("#bloque-propuesta").textContent = d?.bloque ? `Bloque ${d.bloque}` : "—";
  });
  document.querySelectorAll('input[name="condicion"]').forEach((radio) => radio.addEventListener("change", () => {
    const validada = document.querySelector('input[name="condicion"]:checked').value === "validada";
    document.querySelector("#condition-help").textContent = validada
      ? "La propuesta quedará validada desde la V1 y podrá continuar al PDF no editable."
      : "La propuesta quedará disponible para generar el PDF editable de revisión.";
  }));
  document.querySelector("#save-proposal").addEventListener("click", guardarPropuesta);
}

async function guardarPropuesta() {
  const select = document.querySelector("#delegacion-propuesta");
  const registro = catalogoDelegaciones.find((x) => x.delegacion === select.value);
  const message = document.querySelector("#save-message");
  const button = document.querySelector("#save-proposal");
  if (!registro?.region || !["A", "B"].includes(registro?.bloque)) {
    message.innerHTML = '<div class="notice warning">Seleccione una delegación con región y bloque válidos.</div>'; return;
  }
  if (!confirm("¿Confirma que desea guardar esta propuesta en Google Sheets?")) return;
  button.disabled = true;
  button.textContent = "Guardando...";
  try {
    const respuesta = await api.guardarPropuesta({
      token: analisisActual.token,
      delegacion: registro.delegacion,
      region: registro.region,
      bloque: registro.bloque,
      condicion: document.querySelector('input[name="condicion"]:checked').value,
    });
    message.innerHTML = `<div class="notice success"><b>Propuesta guardada correctamente.</b><br>Líneas: ${respuesta.lineas_guardadas ?? 0} · Acciones: ${respuesta.acciones_guardadas ?? 0} · Indicadores: ${respuesta.indicadores_guardados ?? 0}</div>`;
    button.remove();
  } catch (error) {
    message.innerHTML = `<div class="notice error">${escapar(error.message)}</div>`;
  } finally {
    if (button.isConnected) { button.disabled = false; button.textContent = "Guardar propuesta en SIGESS"; }
  }
}

function camposEditablesObservacion(observacion, indice) {
  const elemento = observacion.elemento || {};
  const tipo = observacion.tipo_elemento;

  if (tipo === "LINEA") {
    return `
      <div class="form-grid">
        <label>
          Problemática priorizada
          <textarea
            id="mejora-${indice}-problematica"
            rows="3"
          >${escapar(elemento.PROBLEMATICA_PRIORIZADA || "")}</textarea>
        </label>

        <label>
          Línea de acción
          <textarea
            id="mejora-${indice}-linea"
            rows="4"
          >${escapar(elemento.LINEA_ACCION || "")}</textarea>
        </label>

        <label>
          Justificación técnica
          <textarea
            id="mejora-${indice}-justificacion"
            rows="5"
          >${escapar(
            elemento.JUSTIFICACION_TECNICA ||
            elemento.DESCRIPCION_LINEA ||
            ""
          )}</textarea>
        </label>

        <label>
          Líder estratégico
          <input
            id="mejora-${indice}-lider"
            type="text"
            value="${escapar(elemento.LIDER_ESTRATEGICO || "")}"
          >
        </label>

        <label>
          Co-gestores
          <input
            id="mejora-${indice}-cogestores"
            type="text"
            value="${escapar(elemento.COGESTORES || "")}"
          >
        </label>
      </div>
    `;
  }

if (tipo === "ACCION") {
  return `
    <div class="form-grid">
      <label>
        Acción estratégica
        <textarea
          id="mejora-${indice}-accion"
          rows="5"
        >${escapar(elemento.ACCION_ESTRATEGICA || "")}</textarea>
      </label>

      <label>
        Responsable o líder
        <input
          id="mejora-${indice}-responsable"
          type="text"
          value="${escapar(
            elemento.LIDER_ESTRATEGICO ||
            elemento.RESPONSABLE ||
            ""
          )}"
        >
      </label>

      <label>
        Co-gestores
        <input
          id="mejora-${indice}-cogestores"
          type="text"
          value="${escapar(elemento.COGESTORES || "")}"
        >
      </label>
    </div>
  `;
}

return `
  <div class="form-grid">
    <label>
      Indicador
      <textarea
        id="mejora-${indice}-indicador"
        rows="4"
      >${escapar(elemento.INDICADOR || "")}</textarea>
    </label>

    <label>
      Meta
      <textarea
        id="mejora-${indice}-meta"
        rows="3"
      >${escapar(elemento.META || "")}</textarea>
    </label>

    <label>
      Documentación de respaldo
      <textarea
        id="mejora-${indice}-fuente"
        rows="4"
      >${escapar(elemento.FUENTE_VERIFICACION || "")}</textarea>
    </label>

    <label>
      Responsable o líder
      <input
        id="mejora-${indice}-responsable"
        type="text"
        value="${escapar(
          elemento.LIDER_ESTRATEGICO ||
          elemento.RESPONSABLE ||
          ""
        )}"
      >
    </label>

    <label>
      Co-gestores
      <input
        id="mejora-${indice}-cogestores"
        type="text"
        value="${escapar(elemento.COGESTORES || "")}"
      >
    </label>
  </div>
`;
}


function obtenerDatosModificados(observacion, indice) {
  const tipo = observacion.tipo_elemento;

  if (tipo === "LINEA") {
    return {
      PROBLEMATICA_PRIORIZADA:
        document.querySelector(
          `#mejora-${indice}-problematica`
        )?.value.trim() || "",

      LINEA_ACCION:
        document.querySelector(
          `#mejora-${indice}-linea`
        )?.value.trim() || "",

      DESCRIPCION_LINEA:
        document.querySelector(
          `#mejora-${indice}-justificacion`
        )?.value.trim() || "",

      LIDER_ESTRATEGICO:
        document.querySelector(
          `#mejora-${indice}-lider`
        )?.value.trim() || "",

      COGESTORES:
        document.querySelector(
          `#mejora-${indice}-cogestores`
        )?.value.trim() || "",
    };
  }

  if (tipo === "ACCION") {
    return {
      ACCION_ESTRATEGICA:
        document.querySelector(
          `#mejora-${indice}-accion`
        )?.value.trim() || "",

      RESPONSABLE:
        document.querySelector(
          `#mejora-${indice}-responsable`
        )?.value.trim() || "",

      LIDER_ESTRATEGICO:
        document.querySelector(
          `#mejora-${indice}-responsable`
        )?.value.trim() || "",

      COGESTORES:
        document.querySelector(
          `#mejora-${indice}-cogestores`
        )?.value.trim() || "",
    };
  }

  return {
    INDICADOR:
      document.querySelector(
        `#mejora-${indice}-indicador`
      )?.value.trim() || "",

    META:
      document.querySelector(
        `#mejora-${indice}-meta`
      )?.value.trim() || "",

    FUENTE_VERIFICACION:
      document.querySelector(
        `#mejora-${indice}-fuente`
      )?.value.trim() || "",

    RESPONSABLE:
      document.querySelector(
        `#mejora-${indice}-responsable`
      )?.value.trim() || "",

    LIDER_ESTRATEGICO:
      document.querySelector(
        `#mejora-${indice}-responsable`
      )?.value.trim() || "",

    COGESTORES:
      document.querySelector(
        `#mejora-${indice}-cogestores`
      )?.value.trim() || "",
  };
}


function descripcionUbicacionObservacion(observacion) {
  const partes = [
    `Línea ${observacion.numero_linea}`,
  ];

  if (observacion.numero_accion) {
    partes.push(
      `Acción ${observacion.numero_accion}`
    );
  }

  if (observacion.numero_indicador) {
    partes.push(
      `Indicador ${observacion.numero_indicador}`
    );
  }

  return partes.join(" · ");
}


function tarjetaObservacion(observacion, indice) {
  return `
    <article class="module-card improvement-card">
      <div class="improvement-heading">
        <div>
          <span class="badge">
            ${escapar(observacion.tipo_elemento)}
          </span>

          <h4>
            ${escapar(
              descripcionUbicacionObservacion(observacion)
            )}
          </h4>
        </div>

        <span
          id="estado-mejora-${indice}"
          class="badge warning"
        >
          Pendiente
        </span>
      </div>

      <div class="notice warning">
        <b>Observación recibida:</b><br>
        ${escapar(observacion.observacion || "")}
      </div>

      ${camposEditablesObservacion(
        observacion,
        indice
      )}

      <div class="improvement-actions">
        <button
          class="secondary-action"
          data-guardar-borrador="${indice}"
        >
          Guardar como pendiente
        </button>

        <button
          class="primary-action"
          data-guardar-atendida="${indice}"
        >
          Guardar como atendida
        </button>
      </div>

      <div id="mensaje-mejora-${indice}"></div>
    </article>
  `;
}


async function renderMejoras() {
  analisisActual = null;

  moduleContent.innerHTML = `
    <section class="module-card">
      <h3>Mejorar propuesta</h3>

      <p class="muted">
        Cargue el PDF editable devuelto por la persona revisora.
        El sistema identificará la propuesta, la versión y las
        observaciones registradas.
      </p>

      <div class="upload-row">
        <input
          id="revision-pdf"
          type="file"
          accept=".pdf,application/pdf"
        >

        <button
          id="analyze-pdf-button"
          class="primary-action"
        >
          Analizar PDF de revisión
        </button>
      </div>

      <div id="improvement-message"></div>
    </section>

    <section id="improvement-analysis"></section>
  `;

  document
    .querySelector("#analyze-pdf-button")
    .addEventListener(
      "click",
      analizarPdfRevision
    );
}


async function analizarPdfRevision() {
  const input =
    document.querySelector("#revision-pdf");

  const button =
    document.querySelector("#analyze-pdf-button");

  const message =
    document.querySelector("#improvement-message");

  const section =
    document.querySelector("#improvement-analysis");

  if (!input.files[0]) {
    message.innerHTML = `
      <div class="notice warning">
        Seleccione el PDF editable de revisión.
      </div>
    `;
    return;
  }

  button.disabled = true;
  button.textContent = "Analizando PDF...";
  message.innerHTML = "";
  section.innerHTML = "";

  try {
    const data = await api.analizarPdfRevision(
      input.files[0]
    );

    analisisActual = data;

    renderResultadoMejoras(data);
  } catch (error) {
    message.innerHTML = `
      <div class="notice error">
        ${escapar(error.message)}
      </div>
    `;
  } finally {
    button.disabled = false;
    button.textContent = "Analizar PDF de revisión";
  }
}


function renderResultadoMejoras(data) {
  const revision = data.revision || {};
  const documento = revision.documento || {};
  const revisor = revision.revisor || {};
  const observaciones = revision.observaciones || [];
  const propuesta = data.propuesta || {};
  const resumen = data.resumen_borrador || {};

  const section =
    document.querySelector("#improvement-analysis");

  const aprobado =
    revision.resultado_revision ===
    "Aprobado sin observaciones";

  section.innerHTML = `
    <section class="module-card">
      <h3>Documento identificado</h3>

      <div class="metrics compact">
        <article class="metric">
          <span>Código de control</span>
          <strong>
            ${escapar(documento.codigo_control || "—")}
          </strong>
        </article>

        <article class="metric">
          <span>Versión</span>
          <strong>
            ${escapar(
              propuesta.version ||
              documento.version ||
              "—"
            )}
          </strong>
        </article>

        <article class="metric">
          <span>Delegación</span>
          <strong>
            ${escapar(
              propuesta.delegacion ||
              documento.delegacion ||
              "—"
            )}
          </strong>
        </article>

        <article class="metric">
          <span>Observaciones</span>
          <strong>
            ${observaciones.length}
          </strong>
        </article>
      </div>

      <div class="two-cols status-fields">
        <div>
          <span>Resultado de revisión</span>
          <strong>
            ${escapar(
              revision.resultado_revision ||
              "No seleccionado"
            )}
          </strong>
        </div>

        <div>
          <span>Persona revisora</span>
          <strong>
            ${escapar(revisor.nombre || "No indicada")}
          </strong>
        </div>

        <div>
          <span>Cargo</span>
          <strong>
            ${escapar(revisor.cargo || "No indicado")}
          </strong>
        </div>

        <div>
          <span>Fecha</span>
          <strong>
            ${escapar(revisor.fecha || "No indicada")}
          </strong>
        </div>
      </div>
    </section>

    ${
      aprobado
        ? vistaAprobacionSinObservaciones()
        : vistaObservacionesMejora(
            observaciones,
            resumen
          )
    }
  `;

  if (aprobado) {
    document
      .querySelector("#approve-proposal")
      ?.addEventListener(
        "click",
        aprobarPropuestaRevisada
      );

    return;
  }

  conectarEventosMejoras(observaciones);

  actualizarResumenVisual(
    resumen,
    observaciones.length
  );
}


function vistaAprobacionSinObservaciones() {
  return `
    <section class="module-card">
      <div class="notice success">
        El PDF está marcado como
        <b>aprobado sin observaciones</b>.
        No se generará una nueva versión.
      </div>

      <button
        id="approve-proposal"
        class="primary-action full"
      >
        Confirmar aprobación de la propuesta
      </button>

      <div id="approve-message"></div>
    </section>
  `;
}


function vistaObservacionesMejora(
  observaciones,
  resumen
) {
  if (!observaciones.length) {
    return `
      <section class="module-card">
        <div class="notice warning">
          El PDF no contiene observaciones registradas.
          Verifique que se haya utilizado el PDF editable
          generado por SIGESS.
        </div>
      </section>
    `;
  }

  return `
    <section class="module-card">
      <h3>Avance de atención</h3>

      <div class="metrics compact">
        <article class="metric">
          <span>Total</span>
          <strong id="mejoras-total">
            ${observaciones.length}
          </strong>
        </article>

        <article class="metric">
          <span>Atendidas</span>
          <strong id="mejoras-atendidas">
            ${resumen.atendidas ?? 0}
          </strong>
        </article>

        <article class="metric">
          <span>Pendientes</span>
          <strong id="mejoras-pendientes">
            ${resumen.pendientes ?? observaciones.length}
          </strong>
        </article>
      </div>

      <div id="version-message"></div>
    </section>

    <section class="preview-list">
      ${observaciones
        .map(
          (observacion, indice) =>
            tarjetaObservacion(
              observacion,
              indice
            )
        )
        .join("")}
    </section>

    <section class="module-card">
      <button
        id="create-version-button"
        class="primary-action full"
        disabled
      >
        Crear nueva versión
      </button>

      <div id="create-version-message"></div>
    </section>
  `;
}


function conectarEventosMejoras(observaciones) {
  document
    .querySelectorAll("[data-guardar-borrador]")
    .forEach((button) => {
      button.addEventListener(
        "click",
        () => {
          const indice = Number(
            button.dataset.guardarBorrador
          );

          guardarObservacionMejora(
            observaciones[indice],
            indice,
            "PENDIENTE"
          );
        }
      );
    });

  document
    .querySelectorAll("[data-guardar-atendida]")
    .forEach((button) => {
      button.addEventListener(
        "click",
        () => {
          const indice = Number(
            button.dataset.guardarAtendida
          );

          guardarObservacionMejora(
            observaciones[indice],
            indice,
            "ATENDIDA"
          );
        }
      );
    });

  document
    .querySelector("#create-version-button")
    ?.addEventListener(
      "click",
      crearNuevaVersionMejorada
    );
}


async function guardarObservacionMejora(
  observacion,
  indice,
  estado
) {
  const message =
    document.querySelector(
      `#mensaje-mejora-${indice}`
    );

  const status =
    document.querySelector(
      `#estado-mejora-${indice}`
    );

  const buttons =
    document.querySelectorAll(
      `[data-guardar-borrador="${indice}"],
       [data-guardar-atendida="${indice}"]`
    );

  buttons.forEach(
    (button) => button.disabled = true
  );

  message.innerHTML = `
    <div class="notice info">
      Guardando cambios...
    </div>
  `;

  try {
    const respuesta =
      await api.registrarBorrador({
        token: analisisActual.token,
        campo_pdf: observacion.campo_pdf,
        tipo_elemento:
          observacion.tipo_elemento,
        numero_linea:
          observacion.numero_linea,
        numero_accion:
          observacion.numero_accion,
        numero_indicador:
          observacion.numero_indicador,
        observacion:
          observacion.observacion || "",
        datos_modificados:
          obtenerDatosModificados(
            observacion,
            indice
          ),
        estado,
      });

    status.textContent =
      estado === "ATENDIDA"
        ? "Atendida"
        : "Pendiente";

    status.className =
      estado === "ATENDIDA"
        ? "badge success"
        : "badge warning";

    message.innerHTML = `
      <div class="notice success">
        Cambio guardado correctamente.
      </div>
    `;

    actualizarResumenVisual(
      respuesta.resumen_borrador || {},
      analisisActual.revision
        ?.observaciones?.length || 0
    );
  } catch (error) {
    message.innerHTML = `
      <div class="notice error">
        ${escapar(error.message)}
      </div>
    `;
  } finally {
    buttons.forEach(
      (button) => button.disabled = false
    );
  }
}


function actualizarResumenVisual(
  resumen,
  totalObservaciones
) {
  const atendidas =
    Number(resumen.atendidas ?? 0);

  const pendientes =
    Number(
      resumen.pendientes ??
      Math.max(
        totalObservaciones - atendidas,
        0
      )
    );

  const total =
    Number(
      resumen.total ??
      totalObservaciones
    );

  const totalEl =
    document.querySelector("#mejoras-total");

  const atendidasEl =
    document.querySelector("#mejoras-atendidas");

  const pendientesEl =
    document.querySelector("#mejoras-pendientes");

  const createButton =
    document.querySelector(
      "#create-version-button"
    );

  if (totalEl) {
    totalEl.textContent = total;
  }

  if (atendidasEl) {
    atendidasEl.textContent = atendidas;
  }

  if (pendientesEl) {
    pendientesEl.textContent = pendientes;
  }

  if (createButton) {
    createButton.disabled =
      !resumen.completo;
  }
}


async function crearNuevaVersionMejorada() {
  const button =
    document.querySelector(
      "#create-version-button"
    );

  const message =
    document.querySelector(
      "#create-version-message"
    );

  if (
    !confirm(
      "¿Confirma que todas las observaciones fueron atendidas y desea crear la nueva versión?"
    )
  ) {
    return;
  }

  button.disabled = true;
  button.textContent =
    "Creando nueva versión...";

  try {
    const respuesta =
      await api.crearVersion(
        analisisActual.token
      );

    message.innerHTML = `
      <div class="notice success">
        <b>Nueva versión creada correctamente.</b>
        <br>
        Código de control:
        ${escapar(
          respuesta.codigo_control ||
          respuesta.CODIGO_CONTROL ||
          "—"
        )}
        <br>
        Versión:
        ${escapar(
          respuesta.version ||
          respuesta.VERSION ||
          "—"
        )}
      </div>
    `;

    button.remove();
  } catch (error) {
    message.innerHTML = `
      <div class="notice error">
        ${escapar(error.message)}
      </div>
    `;

    button.disabled = false;
    button.textContent =
      "Crear nueva versión";
  }
}


async function aprobarPropuestaRevisada() {
  const button =
    document.querySelector(
      "#approve-proposal"
    );

  const message =
    document.querySelector(
      "#approve-message"
    );

  if (
    !confirm(
      "¿Confirma que desea aprobar esta propuesta sin observaciones?"
    )
  ) {
    return;
  }

  button.disabled = true;
  button.textContent =
    "Aprobando propuesta...";

  try {
    const respuesta =
      await api.aprobarPropuesta(
        analisisActual.token
      );

    message.innerHTML = `
      <div class="notice success">
        <b>Propuesta aprobada correctamente.</b>
        <br>
        ${escapar(
          respuesta.mensaje ||
          "La versión quedó validada."
        )}
      </div>
    `;

    button.remove();
  } catch (error) {
    message.innerHTML = `
      <div class="notice error">
        ${escapar(error.message)}
      </div>
    `;

    button.disabled = false;
    button.textContent =
      "Confirmar aprobación de la propuesta";
  }
}

function renderPendiente(nombre) {
  moduleContent.innerHTML = `<div class="placeholder"><strong>${nombre}</strong><br><br>Este módulo se migrará en el siguiente bloque sin modificar su lógica de negocio.</div>`;
}

function abrirModulo(modulo) {
  if (modulo === "administracion" && usuarioActual?.rol !== "ADMINISTRADOR") return;
  pageTitle.textContent = titulos[modulo] || "SIGESS";
  document.querySelectorAll(".menu-item").forEach((button) => button.classList.toggle("active", button.dataset.module === modulo));
if (modulo === "inicio") {
  renderInicio();
} else if (modulo === "propuestas") {
  renderPropuestas();
} else if (modulo === "mejoras") {
  renderMejoras();
} else {
  renderPendiente(titulos[modulo]);
}
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  loginMessage.textContent = "";
  if (!usuarioSelect.value || !claveInput.value) { loginMessage.textContent = "Debe seleccionar un usuario e ingresar la clave."; return; }
  loginButton.disabled = true;
  try { const data = await api.login(usuarioSelect.value, claveInput.value); mostrarAplicacion(data.usuario); }
  catch (error) { loginMessage.textContent = error.message; }
  finally { loginButton.disabled = false; }
});

document.querySelector("#main-menu").addEventListener("click", (event) => { const button = event.target.closest("[data-module]"); if (button) abrirModulo(button.dataset.module); });
document.querySelector("#logout-button").addEventListener("click", async () => { try { await api.logout(); } finally { mostrarLogin(); } });

(async function iniciar() {
  await cargarUsuarios();
  try { const data = await api.me(); mostrarAplicacion(data.usuario); }
  catch (_) { mostrarLogin(); }
})();
