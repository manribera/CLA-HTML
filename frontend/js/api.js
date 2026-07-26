async function request(url, options = {}) {

    const headers = {
        ...(options.headers || {})
    };

    if (!(options.body instanceof FormData)) {
        headers["Content-Type"] = "application/json";
    }

    const response = await fetch(url, {
        credentials: "same-origin",
        headers,
        ...options,
    });

    let data = {};

    try {
        data = await response.json();
    } catch (_) {}

    if (!response.ok) {
        const error = new Error(
            data.detail || "Ocurrió un error inesperado."
        );

        error.status = response.status;

        throw error;
    }

    return data;
}


export const api = {

    // ==========================
    // LOGIN
    // ==========================

    usuarios: () =>
        request("/api/auth/usuarios"),

    login: (nombre, clave) =>
        request("/api/auth/login", {
            method: "POST",
            body: JSON.stringify({
                nombre,
                clave,
            }),
        }),

    me: () =>
        request("/api/auth/me"),

    logout: () =>
        request("/api/auth/logout", {
            method: "POST",
        }),

    // ==========================
    // DASHBOARD
    // ==========================

    resumen: () =>
        request("/api/dashboard/resumen"),

    // ==========================
    // PROPUESTAS
    // ==========================

    delegaciones: () =>
        request("/api/propuestas/delegaciones"),

    analizarPropuesta: (archivo) => {

        const form = new FormData();

        form.append(
            "archivo",
            archivo,
        );

        return request(
            "/api/propuestas/analizar",
            {
                method: "POST",
                body: form,
            },
        );
    },

    guardarPropuesta: (datos) => {

        const form = new FormData();

        Object.entries(datos).forEach(
            ([clave, valor]) =>
                form.append(clave, valor)
        );

        return request(
            "/api/propuestas/guardar",
            {
                method: "POST",
                body: form,
            },
        );
    },

    // ==========================
    // MEJORAR PROPUESTA
    // ==========================

    analizarPdfRevision: (archivo) => {

        const form = new FormData();

        form.append(
            "archivo",
            archivo,
        );

        return request(
            "/api/mejoras/analizar-pdf",
            {
                method: "POST",
                body: form,
            },
        );
    },

    registrarBorrador: (datos) =>

        request(
            "/api/mejoras/borrador",
            {
                method: "POST",
                body: JSON.stringify(datos),
            },
        ),

    resumenMejoras: (token) =>

        request(
            `/api/mejoras/resumen/${token}`
        ),

    crearVersion: (token) =>

        request(
            "/api/mejoras/crear-version",
            {
                method: "POST",
                body: JSON.stringify({
                    token,
                }),
            },
        ),

    aprobarPropuesta: (token) =>

        request(
            "/api/mejoras/aprobar",
            {
                method: "POST",
                body: JSON.stringify({
                    token,
                }),
            },
        ),

};