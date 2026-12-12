import os
import time
import uuid
import threading
from pathlib import Path
from typing import Any

import pyodbc
import sqlglot
from sqlglot import exp
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP


# ============================================================
# CONFIGURACIÓN
# ============================================================

# Carga el .env ubicado en la misma carpeta que server.py
BASE_DIR = Path(__file__).resolve().parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE)

SQLSERVER_SERVER = os.getenv("SQLSERVER_SERVER", "localhost")
SQLSERVER_DATABASE = os.getenv("SQLSERVER_DATABASE", "MCP_SQLServer_Demo")
SQLSERVER_DRIVER = os.getenv("SQLSERVER_DRIVER", "ODBC Driver 17 for SQL Server")
SQLSERVER_TIMEOUT = int(os.getenv("SQLSERVER_TIMEOUT", "30"))


# Máximo de filas devueltas a Claude por consulta
MAX_RESULT_ROWS = 500

# Máximo de trabajos almacenados en memoria
MAX_STORED_JOBS = 50


# ============================================================
# SERVIDOR MCP
# ============================================================

mcp = FastMCP("SQL Server Local")


# ============================================================
# ALMACENAMIENTO DE CONSULTAS EN SEGUNDO PLANO
# ============================================================

QUERY_JOBS = {}
QUERY_JOBS_LOCK = threading.Lock()


# ============================================================
# VALIDACIONES
# ============================================================

def validate_config():
    if not SQLSERVER_SERVER or not SQLSERVER_DATABASE:
        raise ValueError("Configura SQLSERVER_SERVER y SQLSERVER_DATABASE.")
    if SQLSERVER_DRIVER not in pyodbc.drivers():
        raise ValueError(f"Controlador ODBC no instalado: {SQLSERVER_DRIVER}")


def validate_read_only_query(sql: str) -> str:
    """Acepta una sola consulta T-SQL y rechaza escritura, incluido SELECT INTO."""
    if not isinstance(sql, str) or not sql.strip():
        raise ValueError("La consulta SQL esta vacia.")
    try:
        statements = [item for item in sqlglot.parse(sql, read="tsql") if item]
    except sqlglot.errors.SqlglotError as exc:
        raise ValueError("La consulta T-SQL no es valida.") from exc
    if len(statements) != 1:
        raise ValueError("Solo se permite una sentencia SELECT o WITH.")
    tree = statements[0]
    if not isinstance(tree, (exp.Select, exp.SetOperation)):
        raise ValueError("Solo se permiten consultas SELECT o WITH.")
    if any(isinstance(node, (exp.DML, exp.DDL, exp.Into, exp.Command))
           for node in tree.walk()):
        raise ValueError("No se permiten operaciones de escritura o administracion.")
    return sql.strip()


def odbc_value(value: str) -> str:
    return "{" + value.replace("}", "}}") + "}"


def get_connection():
    """Abre una conexion independiente; Windows Authentication por defecto."""
    validate_config()
    settings = {
        "DRIVER": SQLSERVER_DRIVER,
        "SERVER": SQLSERVER_SERVER,
        "DATABASE": SQLSERVER_DATABASE,
        "Encrypt": os.getenv("SQLSERVER_ENCRYPT", "yes"),
        "TrustServerCertificate": os.getenv("SQLSERVER_TRUST_SERVER_CERTIFICATE", "no"),
        "APP": "MCP SQL Server Local",
    }
    if os.getenv("SQLSERVER_TRUSTED_CONNECTION", "yes").lower() == "yes":
        settings["Trusted_Connection"] = "yes"
    else:
        user = os.getenv("SQLSERVER_USER")
        password = os.getenv("SQLSERVER_PASSWORD")
        if not user or not password:
            raise ValueError("Faltan SQLSERVER_USER y SQLSERVER_PASSWORD.")
        settings.update(UID=user, PWD=password)
    connection_string = ";".join(
        f"{key}={odbc_value(value)}" for key, value in settings.items()
    )
    conn = pyodbc.connect(connection_string, timeout=8, autocommit=True)
    conn.timeout = SQLSERVER_TIMEOUT
    return conn


def serialize_value(value: Any):
    """
    Convierte valores no serializables a string para que
    puedan ser enviados mediante MCP.
    """

    if value is None:
        return None

    if isinstance(value, (str, int, float, bool)):
        return value

    return str(value)


def rows_to_dicts(cursor, rows):
    """
    Convierte filas de SQL Server a una lista de diccionarios.
    """

    if cursor.description is None:
        return []

    columns = [
        description[0]
        for description in cursor.description
    ]

    result = []

    for row in rows:
        record = {}

        for column, value in zip(columns, row):
            record[str(column)] = serialize_value(value)

        result.append(record)

    return result


# ============================================================
# LIMPIEZA DE JOBS ANTIGUOS
# ============================================================

def cleanup_old_jobs():
    """
    Evita que QUERY_JOBS crezca indefinidamente.
    Conserva únicamente los trabajos más recientes.
    """

    with QUERY_JOBS_LOCK:

        if len(QUERY_JOBS) <= MAX_STORED_JOBS:
            return

        ordered_jobs = sorted(
            [(key, job) for key, job in QUERY_JOBS.items()
             if job["status"] in ("COMPLETED", "ERROR")],
            key=lambda item: item[1].get(
                "created_at",
                0
            )
        )

        jobs_to_remove = (
            len(QUERY_JOBS)
            - MAX_STORED_JOBS
        )

        for job_id, _ in ordered_jobs[:jobs_to_remove]:
            QUERY_JOBS.pop(job_id, None)


# ============================================================
# 1. PROBAR CONEXIÓN
# ============================================================

@mcp.tool()
def test_connection() -> dict:
    """
    Comprueba que la conexión con SQL Server funciona.
    """

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                DB_NAME(),
                SUSER_SNAME();
            """
        )

        row = cursor.fetchone()

        return {
            "status": "OK",
            "database": str(row[0]),
            "user": str(row[1]),
            "server": SQLSERVER_SERVER,
            "driver": SQLSERVER_DRIVER
        }

    finally:
        if conn is not None:
            conn.close()


# ============================================================
# 2. LISTAR SCHEMAS
# ============================================================

@mcp.tool()
def list_schemas() -> list[str]:
    """
    Lista los schemas disponibles para el usuario conectado.
    """

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT schema_name
            FROM information_schema.schemata
            ORDER BY schema_name;
            """
        )

        rows = cursor.fetchall()

        return [
            str(row[0])
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


# ============================================================
# 3. LISTAR TABLAS
# ============================================================

@mcp.tool()
def list_tables(schema: str) -> list[dict]:
    """
    Lista tablas y vistas existentes dentro de un schema.
    """

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                table_name,
                table_type
            FROM information_schema.tables
            WHERE table_schema = ?
            ORDER BY table_name;
            """,
            (schema,)
        )

        rows = cursor.fetchall()

        return [
            {
                "table_name": str(row[0]),
                "table_type": str(row[1])
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


# ============================================================
# 4. DESCRIBIR TABLA
# ============================================================

@mcp.tool()
def describe_table(
    schema: str,
    table: str
) -> list[dict]:
    """
    Muestra las columnas, tipos de datos y posiciones
    de una tabla de SQL Server.
    """

    conn = None

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                column_name,
                data_type,
                ordinal_position,
                is_nullable
            FROM information_schema.columns
            WHERE table_schema = ?
              AND table_name = ?
            ORDER BY ordinal_position;
            """,
            (schema, table)
        )

        rows = cursor.fetchall()

        return [
            {
                "column": str(row[0]),
                "type": str(row[1]),
                "position": int(row[2]),
                "nullable": str(row[3])
            }
            for row in rows
        ]

    finally:
        if conn is not None:
            conn.close()


# ============================================================
# 5. CONSULTA SÍNCRONA
# ============================================================

@mcp.tool()
def execute_query(sql: str) -> dict:
    """
    Ejecuta una consulta SELECT/WITH directamente.

    IMPORTANTE:
    Utilizar esta herramienta solamente para consultas rápidas.

    Para JOIN grandes, agregaciones históricas, consultas sobre
    millones de registros o consultas que puedan tardar varios
    minutos, utilizar start_query en lugar de execute_query.
    """

    query = validate_read_only_query(sql)

    conn = None

    start_time = time.time()

    try:
        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(query)

        if cursor.description is None:
            return {
                "status": "COMPLETED",
                "row_count": 0,
                "elapsed_seconds": round(
                    time.time() - start_time,
                    2
                ),
                "result": []
            }

        rows = cursor.fetchmany(MAX_RESULT_ROWS)

        result = rows_to_dicts(
            cursor,
            rows
        )

        return {
            "status": "COMPLETED",
            "row_count": len(result),
            "max_rows": MAX_RESULT_ROWS,
            "elapsed_seconds": round(
                time.time() - start_time,
                2
            ),
            "result": result
        }

    finally:
        if conn is not None:
            conn.close()


# ============================================================
# MOTOR PARA CONSULTAS EN SEGUNDO PLANO
# ============================================================

def _run_query_job(
    job_id: str,
    sql: str
):
    """
    Ejecuta una consulta en un hilo independiente.
    """

    conn = None

    try:

        with QUERY_JOBS_LOCK:
            QUERY_JOBS[job_id]["status"] = "RUNNING"
            QUERY_JOBS[job_id]["started_at"] = time.time()

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(sql)

        if cursor.description is None:
            result = []
        else:
            rows = cursor.fetchmany(
                MAX_RESULT_ROWS
            )

            result = rows_to_dicts(
                cursor,
                rows
            )

        finished_at = time.time()

        with QUERY_JOBS_LOCK:

            job = QUERY_JOBS.get(job_id)

            if job is None:
                return

            job["status"] = "COMPLETED"
            job["result"] = result
            job["row_count"] = len(result)
            job["finished_at"] = finished_at

            if job["started_at"] is not None:
                job["elapsed_seconds"] = round(
                    finished_at
                    - job["started_at"],
                    2
                )

    except Exception as exc:

        finished_at = time.time()

        with QUERY_JOBS_LOCK:

            job = QUERY_JOBS.get(job_id)

            if job is None:
                return

            job["status"] = "ERROR"
            job["error"] = str(exc)
            job["finished_at"] = finished_at

            if job["started_at"] is not None:
                job["elapsed_seconds"] = round(
                    finished_at
                    - job["started_at"],
                    2
                )

    finally:

        if conn is not None:

            try:
                conn.close()
            except Exception:
                pass


# ============================================================
# 6. INICIAR CONSULTA PESADA
# ============================================================

@mcp.tool()
def start_query(sql: str) -> dict:
    """
    Inicia una consulta pesada en SQL Server sin esperar a que termine.

    DEBE utilizarse para:
    - JOIN grandes
    - comparaciones históricas
    - agregaciones sobre millones de filas
    - consultas de varios meses/años
    - consultas que puedan tardar más de 1-2 minutos

    Devuelve inmediatamente un job_id.

    Después debe utilizarse query_status(job_id).
    """

    query = validate_read_only_query(sql)

    cleanup_old_jobs()

    job_id = str(uuid.uuid4())

    created_at = time.time()

    with QUERY_JOBS_LOCK:

        QUERY_JOBS[job_id] = {
            "job_id": job_id,
            "status": "QUEUED",
            "created_at": created_at,
            "started_at": None,
            "finished_at": None,
            "elapsed_seconds": None,
            "row_count": None,
            "result": None,
            "error": None
        }

    worker = threading.Thread(
        target=_run_query_job,
        args=(
            job_id,
            query
        ),
        daemon=True,
        name=f"sqlserver-query-{job_id[:8]}"
    )

    worker.start()

    return {
        "job_id": job_id,
        "status": "QUEUED",
        "message": (
            "La consulta fue enviada a SQL Server en segundo plano. "
            "No vuelvas a ejecutar el SQL. "
            "Usa query_status con este job_id para revisar "
            "si terminó."
        )
    }


# ============================================================
# 7. CONSULTAR ESTADO
# ============================================================

@mcp.tool()
def query_status(job_id: str) -> dict:
    """
    Consulta el estado de una ejecución iniciada con start_query.

    Estados posibles:
    QUEUED
    RUNNING
    COMPLETED
    ERROR
    """

    with QUERY_JOBS_LOCK:

        job = QUERY_JOBS.get(job_id)

        if job is None:
            raise ValueError(
                f"No existe el job_id: {job_id}"
            )

        status = job["status"]

        response = {
            "job_id": job_id,
            "status": status
        }

        if job["started_at"] is not None:

            end_time = (
                job["finished_at"]
                if job["finished_at"] is not None
                else time.time()
            )

            response["elapsed_seconds"] = round(
                end_time - job["started_at"],
                2
            )

        if status == "COMPLETED":
            response["row_count"] = job[
                "row_count"
            ]

            response["message"] = (
                "La consulta terminó. "
                "Utiliza get_query_result "
                "para obtener los resultados."
            )

        elif status == "RUNNING":

            response["message"] = (
                "La consulta continúa ejecutándose "
                "en SQL Server."
            )

        elif status == "QUEUED":

            response["message"] = (
                "La consulta está en cola."
            )

        elif status == "ERROR":

            response["error"] = job["error"]

        return response


# ============================================================
# 8. OBTENER RESULTADO
# ============================================================

@mcp.tool()
def get_query_result(job_id: str) -> dict:
    """
    Obtiene el resultado de una consulta iniciada
    previamente mediante start_query.
    """

    with QUERY_JOBS_LOCK:

        job = QUERY_JOBS.get(job_id)

        if job is None:
            raise ValueError(
                f"No existe el job_id: {job_id}"
            )

        if job["status"] == "QUEUED":

            return {
                "job_id": job_id,
                "status": "QUEUED",
                "message": (
                    "La consulta todavía está en cola. "
                    "Utiliza query_status más adelante."
                )
            }

        if job["status"] == "RUNNING":

            elapsed = 0

            if job["started_at"] is not None:
                elapsed = round(
                    time.time()
                    - job["started_at"],
                    2
                )

            return {
                "job_id": job_id,
                "status": "RUNNING",
                "elapsed_seconds": elapsed,
                "message": (
                    "La consulta todavía está ejecutándose."
                )
            }

        if job["status"] == "ERROR":

            return {
                "job_id": job_id,
                "status": "ERROR",
                "error": job["error"],
                "elapsed_seconds": job.get(
                    "elapsed_seconds"
                )
            }

        return {
            "job_id": job_id,
            "status": "COMPLETED",
            "row_count": job["row_count"],
            "max_rows": MAX_RESULT_ROWS,
            "elapsed_seconds": job.get(
                "elapsed_seconds"
            ),
            "result": job["result"]
        }


# ============================================================
# 9. LISTAR CONSULTAS EN SEGUNDO PLANO
# ============================================================

@mcp.tool()
def list_query_jobs() -> list[dict]:
    """
    Lista las consultas ejecutadas recientemente
    mediante start_query.
    """

    with QUERY_JOBS_LOCK:

        jobs = []

        for job_id, job in QUERY_JOBS.items():

            item = {
                "job_id": job_id,
                "status": job["status"]
            }

            if job["started_at"] is not None:

                end_time = (
                    job["finished_at"]
                    if job["finished_at"] is not None
                    else time.time()
                )

                item["elapsed_seconds"] = round(
                    end_time
                    - job["started_at"],
                    2
                )

            if job["row_count"] is not None:
                item["row_count"] = job[
                    "row_count"
                ]

            if job["error"]:
                item["error"] = job["error"]

            jobs.append(item)

        return jobs


# ============================================================
# INICIAR MCP
# ============================================================

if __name__ == "__main__":
    mcp.run()