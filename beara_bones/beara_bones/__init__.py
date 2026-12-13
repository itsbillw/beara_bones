"""
Use PyMySQL as the MySQLdb implementation for Django (MariaDB/MySQL on Raspberry Pi).

Django (5.2+) refuses MySQLdb drivers that report a version below mysqlclient 2.2.1.
PyMySQL's compatibility shim reports 1.4.6, so advertise a compatible version before
installing it. PyMySQL is pure Python, which avoids compiling mysqlclient on the Pi.
"""

import pymysql

pymysql.version_info = (2, 2, 1, "final", 0)
pymysql.install_as_MySQLdb()
