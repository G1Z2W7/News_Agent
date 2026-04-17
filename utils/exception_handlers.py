from fastapi import HTTPException
from sqlalchemy.exc import SQLAlchemyError, IntegrityError

from utils.exception import sqlalchemy_error_handler, integrity_error_handler, http_exception_handler, \
    general_exception_handler


def register_exception_handler(app):
    """注册异常处理函数 子类在前面，父类在后面 具体在前，抽象在后"""
    app.add_exception_handler(HTTPException, http_exception_handler)
    app.add_exception_handler(IntegrityError, integrity_error_handler)
    app.add_exception_handler(SQLAlchemyError, sqlalchemy_error_handler)
    app.add_exception_handler(Exception, general_exception_handler)



