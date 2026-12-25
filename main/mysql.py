"""Lets Django use PyMySQL when the compiled mysqlclient driver is not installed."""


def use_available_driver():
    try:
        import MySQLdb  # noqa: F401
    except ImportError:
        import pymysql

        # Django checks the mysqlclient version; PyMySQL offers the same interface.
        pymysql.version_info = (2, 2, 7, 'final', 0)
        pymysql.install_as_MySQLdb()
