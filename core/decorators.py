import logging
from collections.abc import Callable
from functools import wraps
from typing import Any, Concatenate

from ..definitions import Action
from ..definitions.protocols import FunctionWithExtras

logging.basicConfig(level=logging.DEBUG, format="%(levelname)s:%(name)s:%(message)s")


def intercept_method_call[**P, S, R](
    self_action: Action[[S]] | None = None,
):
    def decorator(
        func: Callable[Concatenate[S, P], R],
    ) -> Callable[Concatenate[S, P], R]:

        @wraps(func)
        def wrapper(self: S, *args: P.args, **kwargs: P.kwargs) -> R:
            val = func(self, *args, **kwargs)
            if self_action is not None:
                self_action(self)

            return val

        return wrapper

    return decorator


def intercept_return[**P, S](action: Action[[S]]):
    def decorator(func: Callable[P, S]) -> Callable[P, S]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> S:
            data = func(*args, **kwargs)
            action(data)
            return data

        return wrapper

    return decorator


def intercept_methods[T](
    *method_names: str,
    event_name: str = "_event",
) -> Callable[[type[T]], type[T]]:
    def wrapper(cls: type[T]) -> type[T]:

        def create_wrapper[**P, S](
            method: Callable[Concatenate[T, P], S],
        ) -> Callable[Concatenate[T, P], S]:
            @wraps(method)
            def wrapper(self: T, *args: P.args, **kwargs: P.kwargs):
                result = method(self, *args, **kwargs)
                getattr(self, event_name).emit(self)
                return result

            return wrapper

        for name in method_names:
            method = getattr(cls, name, None)

            if callable(method):
                setattr(cls, name, create_wrapper(method))

        return cls

    return wrapper


def frozen[**P, T](func: Callable[P, T]) -> Callable[P, Callable[[], T]]:
    def inner(*args: P.args, **kwargs: P.kwargs) -> Callable[[], T]:
        def manager() -> T:
            return func(*args, **kwargs)

        return manager

    return inner


def partial_frozen[**P, T, L](
    func: Callable[Concatenate[L, P], T],
) -> Callable[P, Callable[[L], T]]:
    def inner(*args: P.args, **kwargs: P.kwargs) -> Callable[[L], T]:
        def manager(val: L) -> T:
            return func(val, *args, **kwargs)

        return manager

    return inner


def debug[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    logger = logging.getLogger(func.__module__)

    def inner(*args: P.args, **kwargs: P.kwargs) -> T:
        val = func(*args, **kwargs)

        logger.debug(
            f"\nfunction: {getattr(func, '__name__', '<Unknown>')}\nargs: {args}\nkwargs: {kwargs}\nresult: {val}\n\n"
        )
        return val

    return inner


def garbage_collector[**P, R](func: Callable[P, R]) -> FunctionWithExtras[P, R]:
    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> R:
        return func(*args, **kwargs)

    return wrapper


def after_init[T](func: Callable[[T], None]) -> Callable[[type[T]], type[T]]:
    def decorator(cls: type[T]) -> type[T]:
        original_init = cls.__init__

        @wraps(original_init)
        def __init__(self: T, *args: Any, **kwargs: Any) -> None:
            original_init(self, *args, **kwargs)
            func(self)

        setattr(cls, "__init__", __init__)
        return cls

    return decorator


def after_call[**P, R](
    func: Callable[Concatenate[R, P], Any],
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    def decorator(func2: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            val = func2(*args, **kwargs)
            func(val, *args, **kwargs)
            return val

        return wrapper

    return decorator


__all__ = [
    "debug",
    "frozen",
    "intercept_method_call",
    "intercept_methods",
    "intercept_return",
    "partial_frozen",
    "after_init",
]
