import sys
from types import ModuleType
from unittest.mock import Mock, patch

import pytest

from crudlib import MySQL


def uri(driver=""):
    return "mysql{}://user:p%40ss@db.example.org:3310/sample?charset=utf8".format(driver)


@pytest.mark.parametrize("suffix", ["", "+pymysql"])
def test_default_driver(suffix):
    with patch("crudlib.mysql.pymysql.connect") as connect:
        db = MySQL(uri(suffix))
        connect.assert_called_once()
        assert connect.call_args[1]["cursorclass"].__name__ == "DictCursor"
        assert connect.call_args[1]["db"] == "sample"
        db.query("items")
        connect.return_value.cursor.assert_called_once_with()


def test_connector_uses_dictionary_cursor_and_decoded_parameters(monkeypatch):
    mysql = ModuleType("mysql")
    mysql.connector = Mock()
    monkeypatch.setitem(sys.modules, "mysql", mysql)
    monkeypatch.setitem(sys.modules, "mysql.connector", mysql.connector)
    with patch("crudlib.mysql.pymysql.connect") as default:
        db = MySQL(uri("+mysqlconnector"))
        default.assert_not_called()
    mysql.connector.connect.assert_called_once_with(
        host="db.example.org", port=3310, user="user",
        password="p@ss", database="sample", charset="utf8"
    )
    connection = mysql.connector.connect.return_value
    connection.cursor.return_value.fetchall.return_value = [{"id": 1}]
    assert db.query("items") == [{"id": 1}]
    connection.cursor.return_value.fetchall.return_value = []
    assert db.query("items") == ()
    connection.cursor.assert_called_once_with(dictionary=True)


def test_explicit_driver_takes_precedence(monkeypatch):
    module = ModuleType("MySQLdb")
    module.connect = Mock()
    module.cursors = ModuleType("MySQLdb.cursors")
    module.cursors.DictCursor = object()
    monkeypatch.setitem(sys.modules, "MySQLdb", module)
    monkeypatch.setitem(sys.modules, "MySQLdb.cursors", module.cursors)

    db = MySQL(uri("+pymysql"), driver="mysqldb")
    assert module.connect.call_args[1]["cursorclass"] is module.cursors.DictCursor
    db.query("items")
    module.connect.return_value.cursor.assert_called_once_with()


def test_missing_optional_driver_does_not_fall_back(monkeypatch):
    monkeypatch.setitem(sys.modules, "MySQLdb", None)
    with patch("crudlib.mysql.pymysql.connect") as connect:
        with pytest.raises(ImportError):
            MySQL(uri("+mysqldb"))
        connect.assert_not_called()


def test_unknown_driver_does_not_connect():
    with patch("crudlib.mysql.pymysql.connect") as connect:
        with pytest.raises(ValueError, match="Unsupported MySQL driver"):
            MySQL(uri("+unknown"))
        connect.assert_not_called()
