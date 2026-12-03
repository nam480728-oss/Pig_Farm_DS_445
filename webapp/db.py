"""Cơ sở dữ liệu MySQL duy nhất cho webapp giám sát trang trại lợn."""
import json
import os
import re
from pathlib import Path

import pymysql
from pymysql.cursors import DictCursor

# TT_DATA: thư mục chứa ảnh camera / video / recordings (có thể trỏ sang thư mục tạm khi test)
DATA_DIR = Path(os.environ.get("TT_DATA") or Path(__file__).parent / "data")


def mysql_config(include_db=True):
    cfg = {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "charset": "utf8mb4",
    }
    if include_db:
        db_name = os.environ.get("TT_MYSQL_DB") or os.environ.get("MYSQL_DB", "trang_trai")
        if not re.match(r"^[A-Za-z0-9_]+$", db_name):
            raise ValueError(f"Tên database MySQL không hợp lệ: {db_name!r}")
        cfg["database"] = db_name
    return cfg


SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS o_chuong (
        ma          VARCHAR(50)  NOT NULL,
        ten         VARCHAR(255) NOT NULL,
        so_dang_ky  INT          NOT NULL DEFAULT 0,
        camera      VARCHAR(500) NULL,
        vung_json   LONGTEXT     NULL,
        PRIMARY KEY (ma)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS dan (
        ma          VARCHAR(50) NOT NULL,
        o           VARCHAR(50) NOT NULL,
        so_con      INT         NOT NULL,
        ngay_nhap   VARCHAR(50) NOT NULL,
        kg_nhap_tb  DOUBLE      NULL,
        moc_kg_ngay DOUBLE      NOT NULL DEFAULT 0.7,
        PRIMARY KEY (ma),
        CONSTRAINT fk_dan_o_chuong FOREIGN KEY (o) REFERENCES o_chuong(ma)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS lan_do (
        id        INT          NOT NULL AUTO_INCREMENT,
        dan       VARCHAR(50)  NOT NULL,
        con_id    VARCHAR(100) NOT NULL,
        thoi_gian VARCHAR(50)  NOT NULL,
        kg        DOUBLE       NOT NULL,
        anh       VARCHAR(500) NULL,
        PRIMARY KEY (id),
        CONSTRAINT fk_lan_do_dan FOREIGN KEY (dan) REFERENCES dan(ma)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS su_kien (
        id         INT          NOT NULL AUTO_INCREMENT,
        loai       VARCHAR(50)  NOT NULL,
        o          VARCHAR(50)  NOT NULL,
        thoi_gian  VARCHAR(50)  NOT NULL,
        muc        VARCHAR(50)  NOT NULL,
        anh        VARCHAR(500) NULL,
        du_lieu    LONGTEXT     NOT NULL,
        trang_thai VARCHAR(50)  NOT NULL DEFAULT 'moi',
        hien_ngay  TINYINT(1)   NOT NULL DEFAULT 0,
        PRIMARY KEY (id),
        INDEX ix_su_kien_tg (thoi_gian DESC)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
    """
    CREATE TABLE IF NOT EXISTS cai_dat (
        khoa    VARCHAR(100) NOT NULL,
        gia_tri LONGTEXT     NOT NULL,
        PRIMARY KEY (khoa)
    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
    """,
]

DEFAULT_SETTINGS = {
    "gio_canh_gac": {"bat": True, "tu": "20:00", "den": "05:00"},
    "gio_dem": {"bat": True, "tu": "07:00", "den": "07:15", "phut": 15},
    "gio_cho_an": ["06:30", "11:30", "17:00"],
    "tu_dong": {
        "dem_lon": True,
        "canh_gac": True,
        "phat_trien": True,
        "phat_trien_tu": "08:00",
        "phat_trien_den": "09:00",
        "an_uong": True,
        "phut_an": 30,
        "lac_chuong": True,
        "lac_chuong_tu": "00:00",
        "lac_chuong_den": "23:59",
        "suc_khoe": True,
        "suc_khoe_tu": "00:00",
        "suc_khoe_den": "23:59",
    },
    "nguong": {
        "lac_chuong_giay": 5,
        "lac_chuong_bao_lai_phut": 5,
        "nguoi_khung_lien_tiep": 10,
        "dem_giu_giay": 5,
        "tho_nhanh_nhip_phut": 40,
        "coi_phan_tram": 15,
        "lon_nhanh_phan_tram": 15,
    },
}


class _Row(dict):
    """Hỗ trợ truy cập cả theo tên cột (r['ma']) lẫn vị trí (r[0]) như sqlite3.Row."""

    def __getitem__(self, key):
        if isinstance(key, int):
            return list(self.values())[key]
        return super().__getitem__(key)


class _CursorWrapper:
    """Bọc con trỏ PyMySQL để dùng được fetchone/fetchall/iter trực tiếp từ execute()."""

    def __init__(self, cur):
        self._cur = cur

    @property
    def lastrowid(self):
        return self._cur.lastrowid

    @property
    def rowcount(self):
        return self._cur.rowcount

    def fetchone(self):
        r = self._cur.fetchone()
        return _Row(r) if r is not None else None

    def fetchall(self):
        return [_Row(r) for r in self._cur.fetchall()]

    def __iter__(self):
        return (_Row(r) for r in self._cur.fetchall())


class _ConnWrapper:
    """Quản lý giao dịch MySQL tương thích cú pháp `with db.connect() as c:`."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=None):
        cur = self._conn.cursor()
        cur.execute(sql, params)
        return _CursorWrapper(cur)

    def executemany(self, sql, seq_of_params):
        cur = self._conn.cursor()
        cur.executemany(sql, seq_of_params)
        return _CursorWrapper(cur)

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        self._conn.close()

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if exc_type:
                self._conn.rollback()
            else:
                self._conn.commit()
        finally:
            self._conn.close()


def connect():
    cfg = mysql_config(include_db=True)
    conn = pymysql.connect(**cfg, cursorclass=DictCursor, autocommit=False)
    return _ConnWrapper(conn)


def init_db():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_name = mysql_config(include_db=True)["database"]
    root_conn = pymysql.connect(**mysql_config(include_db=False), autocommit=True)
    try:
        with root_conn.cursor() as cur:
            cur.execute(
                f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
            )
    finally:
        root_conn.close()

    with connect() as c:
        for stmt in SCHEMA_STATEMENTS:
            c.execute(stmt)
        for k, v in DEFAULT_SETTINGS.items():
            c.execute(
                "INSERT IGNORE INTO cai_dat(khoa, gia_tri) VALUES (%s, %s)",
                (k, json.dumps(v, ensure_ascii=False)),
            )


def get_settings(conn):
    """Đọc cài đặt; khoá con mới thêm ở bản sau (trong DEFAULT_SETTINGS) tự có giá trị mặc định."""
    st = {r["khoa"]: json.loads(r["gia_tri"]) for r in conn.execute("SELECT * FROM cai_dat")}
    for k, v in DEFAULT_SETTINGS.items():
        if isinstance(v, dict):
            st[k] = {**v, **st.get(k, {})}
        else:
            st.setdefault(k, v)
    return st


def row_to_event(r):
    d = dict(r)
    d["du_lieu"] = json.loads(d["du_lieu"] or "{}")
    return d
