"""
database.py
-----------
SQLite database wrapper for:
- search history
- papers metadata
- mapping between searches and papers
"""

import sqlite3
from typing import List, Dict, Any, Optional
from pathlib import Path


DB_NAME = "research_app.db"


class Database:
    def __init__(self, db_path: str = DB_NAME):
        self.db_path = Path(db_path)
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def _create_tables(self):
        cur = self.conn.cursor()

        cur.execute(
            """
            PRAGMA foreign_keys = ON;
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS searches (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                keywords TEXT NOT NULL,
                year_from INTEGER,
                year_to INTEGER,
                created_at TEXT DEFAULT (datetime('now'))
            );
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS papers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                authors TEXT,
                year INTEGER,
                abstract TEXT,
                source TEXT,
                url TEXT UNIQUE,
                pdf_url TEXT
            );
            """
        )

        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS search_results (
                search_id INTEGER,
                paper_id INTEGER,
                PRIMARY KEY (search_id, paper_id),
                FOREIGN KEY (search_id) REFERENCES searches (id) ON DELETE CASCADE,
                FOREIGN KEY (paper_id) REFERENCES papers (id) ON DELETE CASCADE
            );
            """
        )

        self.conn.commit()

    # ---------------- Search operations ---------------- #

    def add_search(self, keywords: str, year_from: int, year_to: int) -> int:
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT INTO searches (keywords, year_from, year_to)
            VALUES (?, ?, ?)
            """,
            (keywords, year_from, year_to),
        )
        self.conn.commit()
        return cur.lastrowid

    def get_all_searches(self) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT id, keywords, year_from, year_to, created_at
            FROM searches
            ORDER BY datetime(created_at) DESC
            """
        )
        rows = cur.fetchall()
        return [dict(row) for row in rows]

    def delete_search(self, search_id: int):
        cur = self.conn.cursor()
        cur.execute(
            "DELETE FROM searches WHERE id = ?",
            (search_id,),
        )
        self.conn.commit()

    def clear_history(self):
        cur = self.conn.cursor()
        cur.execute("DELETE FROM search_results")
        cur.execute("DELETE FROM searches")
        self.conn.commit()

    # ---------------- Paper operations ---------------- #

    def add_or_get_paper(
        self,
        title: str,
        authors: str,
        year: int,
        abstract: str,
        source: str,
        url: str,
        pdf_url: str,
    ) -> int:
        """
        Inserts a paper if not existing (based on URL), returns paper id.
        """
        cur = self.conn.cursor()
        cur.execute(
            "SELECT id FROM papers WHERE url = ?",
            (url,),
        )
        row = cur.fetchone()
        if row:
            return row["id"]

        cur.execute(
            """
            INSERT INTO papers
            (title, authors, year, abstract, source, url, pdf_url)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (title, authors, year, abstract, source, url, pdf_url),
        )
        self.conn.commit()
        return cur.lastrowid

    def link_search_paper(self, search_id: int, paper_id: int):
        cur = self.conn.cursor()
        cur.execute(
            """
            INSERT OR IGNORE INTO search_results (search_id, paper_id)
            VALUES (?, ?)
            """,
            (search_id, paper_id),
        )
        self.conn.commit()

    def get_papers_for_search(self, search_id: int) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute(
            """
            SELECT p.*
            FROM papers p
            JOIN search_results sr ON sr.paper_id = p.id
            WHERE sr.search_id = ?
            ORDER BY p.year DESC, p.title ASC
            """,
            (search_id,),
        )
        rows = cur.fetchall()
        return [dict(row) for row in rows]

    def close(self):
        self.conn.close()
