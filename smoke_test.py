"""Prueba real del transporte MCP stdio y la base demo (solo lectura)."""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    base = Path(__file__).resolve().parent
    params = StdioServerParameters(
        command=sys.executable, args=[str(base / "server.py")]
    )
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            discovered = await session.list_tools()
            expected = {
                "test_connection", "list_schemas", "list_tables", "describe_table",
                "execute_query", "start_query", "query_status", "get_query_result",
                "list_query_jobs",
            }
            assert {tool.name for tool in discovered.tools} == expected

            async def call(name, arguments=None):
                response = await session.call_tool(name, arguments or {})
                assert not response.isError, response
                data = response.structuredContent
                if data is None:
                    return json.loads(response.content[0].text)
                return data.get("result", data) if name in {
                    "list_schemas", "list_tables", "describe_table", "list_query_jobs"
                } else data

            connection = await call("test_connection")
            assert connection["database"] == "MCP_SQLServer_Demo", connection
            print("Conexion:", json.dumps(connection, ensure_ascii=True))
            assert "dbo" in await call("list_schemas")
            tables = await call("list_tables", {"schema": "dbo"})
            assert any(table["table_name"] == "ProductosDemo" for table in tables)
            columns = await call("describe_table", {"schema": "dbo", "table": "ProductosDemo"})
            assert len(columns) == 6, columns
            assert await call("list_tables", {"schema": "dbo' OR 1=1 --"}) == []
            query = "SELECT * FROM dbo.ProductosDemo ORDER BY id"
            result = await call("execute_query", {"sql": query})
            assert result["row_count"] == 5, result
            assert result["result"][0]["precio"] == "85.50", result
            print("Productos:", json.dumps(result["result"], ensure_ascii=True))
            cte = await call("execute_query", {"sql":
                "WITH p AS (SELECT * FROM dbo.ProductosDemo) SELECT COUNT(*) AS total FROM p"})
            assert cte["result"][0]["total"] == 5
            limited = await call("execute_query", {"sql":
                "SELECT a.id FROM dbo.ProductosDemo a CROSS JOIN dbo.ProductosDemo b "
                "CROSS JOIN dbo.ProductosDemo c CROSS JOIN dbo.ProductosDemo d"})
            assert limited["row_count"] == 500, limited
            for sql in [
                "DELETE FROM dbo.ProductosDemo",
                "SELECT * INTO dbo.NoDebeCrearse FROM dbo.ProductosDemo",
                "SELECT 1; DELETE FROM dbo.ProductosDemo",
                "WITH p AS (SELECT id FROM dbo.ProductosDemo) DELETE FROM p",
            ]:
                response = await session.call_tool("execute_query", {"sql": sql})
                assert response.isError, sql
            job = await call("start_query", {"sql": query})
            async with asyncio.timeout(15):
                while True:
                    status = await call("query_status", {"job_id": job["job_id"]})
                    if status["status"] in ("COMPLETED", "ERROR"):
                        break
                    await asyncio.sleep(0.1)
            assert status["status"] == "COMPLETED", status
            background = await call("get_query_result", {"job_id": job["job_id"]})
            assert background["result"] == result["result"]
            jobs = await call("list_query_jobs")
            assert any(item["job_id"] == job["job_id"] for item in jobs)
            print("OK: 9 herramientas MCP, 5 productos, CTE, limite de 500 filas, "
                  "rechazo de escritura y consulta en segundo plano.")


if __name__ == "__main__":
    asyncio.run(main())
