"""Pruebas unitarias sin conexion a SQL Server."""
import unittest
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from server import rows_to_dicts, validate_read_only_query


class QueryValidationTests(unittest.TestCase):
    def test_accepts_tsql_queries(self):
        queries = [
            "SELECT TOP (5) * FROM dbo.ProductosDemo;",
            "WITH p AS (SELECT 1 AS id) SELECT id FROM p",
            "SELECT 1 AS id UNION ALL SELECT 2",
            "-- comentario\nSELECT 'DELETE' AS texto",
        ]
        for query in queries:
            with self.subTest(query=query):
                self.assertEqual(validate_read_only_query(query), query)

    def test_rejects_writes_and_multiple_statements(self):
        queries = [
            "", "SELECT 1; SELECT 2", "DELETE FROM dbo.ProductosDemo",
            "SELECT * INTO dbo.Copia FROM dbo.ProductosDemo",
            "WITH p AS (SELECT id FROM dbo.ProductosDemo) DELETE FROM p",
            "SELECT 1; DROP TABLE dbo.ProductosDemo",
            "EXEC sp_who", "UPDATE dbo.ProductosDemo SET stock = 0",
        ]
        for query in queries:
            with self.subTest(query=query):
                with self.assertRaises(ValueError):
                    validate_read_only_query(query)


class SerializationTests(unittest.TestCase):
    def test_preserves_decimal_precision_dates_and_nulls(self):
        cursor = SimpleNamespace(description=[("precio",), ("fecha",), ("nota",)])
        rows = [(Decimal("85.50"), date(2026, 12, 1), None)]
        self.assertEqual(rows_to_dicts(cursor, rows), [
            {"precio": "85.50", "fecha": "2026-12-01", "nota": None}
        ])


if __name__ == "__main__":
    unittest.main()
