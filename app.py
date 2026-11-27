import re
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# Datos iniciales simulados para la demostración
INITIAL_STUDENTS = [
    {
        "id": "st-1",
        "nombre": "Valeria Mendoza Ríos",
        "noControl": "22660148",
        "carrera": "Ing. en Sistemas Computacionales",
        "semestre": 3,
        "modalidad": "Grupal",
        "asistencias": 5,
        "calificacion": 96,
        "diagnosticoCompletado": True,
        "canalizacion": "Ninguna",
        "canalizacionAtendida": False,
        "encuestaCompletada": True,
    },
    {
        "id": "st-2",
        "nombre": "Diego Armando Torres",
        "noControl": "22660219",
        "carrera": "Ing. Industrial",
        "semestre": 1,
        "modalidad": "Grupal",
        "asistencias": 4,
        "calificacion": 85,
        "diagnosticoCompletado": True,
        "canalizacion": "Asesoría Académica",
        "canalizacionAtendida": False,
        "encuestaCompletada": False,
    },
    {
        "id": "st-3",
        "nombre": "Sofía Hernández Castillo",
        "noControl": "23660085",
        "carrera": "Ing. en Gestión Empresarial",
        "semestre": 2,
        "modalidad": "Individual",
        "asistencias": 3,
        "calificacion": 68,
        "diagnosticoCompletado": False,
        "canalizacion": "Psicología",
        "canalizacionAtendida": True,
        "encuestaCompletada": False,
    },
]

ALLOWED_CAREERS = {
    "Ing. en Sistemas Computacionales",
    "Ing. Industrial",
    "Ing. en Gestión Empresarial",
    "Ing. Civil",
    "Contador Público",
}
ALLOWED_MODALITIES = {"Grupal", "Individual"}
ALLOWED_REFERRALS = {"Ninguna", "Asesoría Académica", "Psicología", "Servicio Médico", "Becas"}

# Lista activa en memoria
students = [dict(student) for student in INITIAL_STUDENTS]


def find_student(student_id: str) -> dict | None:
    """Busca un estudiante por su ID."""
    return next((student for student in students if student["id"] == student_id), None)


def evaluate_student(student: dict) -> dict:
    """Revisa los 5 criterios para acreditar tutorías."""
    missing = []

    ok_asistencias = student["asistencias"] >= 4
    if not ok_asistencias:
        missing.append(f"Asistencia ({student['asistencias']}/5, mín. 4)")

    ok_calificacion = student["calificacion"] >= 70
    if not ok_calificacion:
        missing.append(f"Calificación ({student['calificacion']}/100, mín. 70)")

    ok_diagnostico = student["diagnosticoCompletado"]
    if not ok_diagnostico:
        missing.append("Diagnóstico inicial / FODA")

    ok_canalizacion = student["canalizacion"] == "Ninguna" or student["canalizacionAtendida"]
    if not ok_canalizacion:
        missing.append(f"Cerrar canalización ({student['canalizacion']})")

    ok_encuesta = student["encuestaCompletada"]
    if not ok_encuesta:
        missing.append("Encuesta del estudiante")

    accredited = len(missing) == 0
    folio = f"TECNM-MAT-2026-{student['noControl'][-4:]}" if accredited else None

    return {
        "accredited": accredited,
        "estatus": "Acreditado" if accredited else "En Proceso",
        "folio": folio,
        "missing": missing,
        "checks": {
            "okAsistencias": ok_asistencias,
            "okCalificacion": ok_calificacion,
            "okDiagnostico": ok_diagnostico,
            "okCanalizacion": ok_canalizacion,
            "okEncuesta": ok_encuesta,
        },
    }


def serialize_students() -> list[dict]:
    """Devuelve la lista de estudiantes incluyendo el resultado de su evaluación."""
    return [{**student, "evaluation": evaluate_student(student)} for student in students]


@app.route("/")
def index():
    """Sirve la interfaz principal del portal."""
    return render_template("index.html")


@app.route("/api/students", methods=["GET"])
def get_students():
    """Obtiene todos los estudiantes registrados."""
    return jsonify({"students": serialize_students()})


@app.route("/api/students", methods=["POST"])
def create_student():
    """Valida y registra un nuevo estudiante."""
    data = request.get_json(silent=True) or {}

    nombre = str(data.get("nombre", "")).strip()
    no_control = str(data.get("noControl", "")).strip()
    carrera = str(data.get("carrera", "")).strip()
    modalidad = str(data.get("modalidad", "Grupal")).strip()

    try:
        semestre = int(data.get("semestre", 1))
    except (TypeError, ValueError):
        return jsonify({"error": "El semestre debe ser un número entero."}), 400

    if len(nombre) < 3:
        return jsonify({"error": "El nombre debe tener al menos 3 caracteres."}), 400

    if not re.fullmatch(r"\d{8}", no_control):
        return jsonify({"error": "El número de control debe tener 8 dígitos numéricos."}), 400

    if not 1 <= semestre <= 12:
        return jsonify({"error": "El semestre debe estar entre 1 y 12."}), 400

    if carrera not in ALLOWED_CAREERS:
        return jsonify({"error": "La carrera seleccionada no es válida."}), 400

    if modalidad not in ALLOWED_MODALITIES:
        return jsonify({"error": "La modalidad seleccionada no es válida."}), 400

    if any(student["noControl"] == no_control for student in students):
        return jsonify({"error": f"Ya existe un estudiante con el número de control {no_control}."}), 409

    new_student = {
        "id": f"st-{len(students) + 1}-{no_control}",
        "nombre": nombre,
        "noControl": no_control,
        "carrera": carrera,
        "semestre": semestre,
        "modalidad": modalidad,
        "asistencias": 1 if data.get("asistencia1") else 0,
        "calificacion": 0,
        "diagnosticoCompletado": bool(data.get("diagnosticoCompletado", False)),
        "canalizacion": "Ninguna",
        "canalizacionAtendida": False,
        "encuestaCompletada": False,
    }

    students.insert(0, new_student)
    serialized_new = {**new_student, "evaluation": evaluate_student(new_student)}

    return jsonify({"student": serialized_new, "students": serialize_students()}), 201


@app.route("/api/students/<student_id>", methods=["PATCH"])
def update_student(student_id: str):
    """Valida y actualiza campos de seguimiento de un estudiante."""
    student = find_student(student_id)
    if not student:
        return jsonify({"error": "Estudiante no encontrado."}), 404

    data = request.get_json(silent=True) or {}

    if "asistencias" in data:
        try:
            asistencias = int(data["asistencias"])
        except (TypeError, ValueError):
            return jsonify({"error": "Las asistencias deben ser un número entero."}), 400
        if not 0 <= asistencias <= 5:
            return jsonify({"error": "Las asistencias deben estar entre 0 y 5."}), 400
        student["asistencias"] = asistencias

    if "calificacion" in data:
        try:
            calificacion = int(data["calificacion"])
        except (TypeError, ValueError):
            return jsonify({"error": "La calificación debe ser un número entero."}), 400
        if not 0 <= calificacion <= 100:
            return jsonify({"error": "La calificación debe estar entre 0 y 100."}), 400
        student["calificacion"] = calificacion

    if "diagnosticoCompletado" in data:
        student["diagnosticoCompletado"] = bool(data["diagnosticoCompletado"])

    if "canalizacion" in data:
        canalizacion = str(data["canalizacion"]).strip()
        if canalizacion not in ALLOWED_REFERRALS:
            return jsonify({"error": "El tipo de canalización no es válido."}), 400
        student["canalizacion"] = canalizacion
        if canalizacion == "Ninguna":
            student["canalizacionAtendida"] = False

    if "canalizacionAtendida" in data:
        student["canalizacionAtendida"] = bool(data["canalizacionAtendida"])

    if "encuestaCompletada" in data:
        student["encuestaCompletada"] = bool(data["encuestaCompletada"])

    serialized_student = {**student, "evaluation": evaluate_student(student)}
    return jsonify({"student": serialized_student, "students": serialize_students()})


@app.route("/api/reset", methods=["POST"])
def reset_students():
    """Restaura los datos iniciales de demostración."""
    global students
    students = [dict(student) for student in INITIAL_STUDENTS]
    return jsonify({"students": serialize_students()})


if __name__ == "__main__":
    app.run(debug=True)