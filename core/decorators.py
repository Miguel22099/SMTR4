"""Function and class decorators."""

from collections.abc import Callable
from functools import wraps
from typing import Any, Concatenate, dataclass_transform

from ..definitions import Action, IllegalExpression
from ..definitions.protocols import FunctionWithExtras


def intercept_method_call[**P, S, R](
    self_action: Action[[S]] | None = None,
):
    """Runs ``self_action(self)`` after every call to the decorated method."""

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
    """Passes the decorated function's return value to ``action``, then returns it."""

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
    """Class decorator: emits ``self.<event_name>`` after each listed method.

    Missing or non-callable attributes are ignored, so it is safe to list
    methods that a subclass may not define.
    """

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
    """Fix all arguments of ``func`` and return a zero-argument callable.

    Handy to store a deferred call: ``task = frozen(work)(a, b)`` then
    ``task()`` later.
    """

    def inner(*args: P.args, **kwargs: P.kwargs) -> Callable[[], T]:
        def manager() -> T:
            return func(*args, **kwargs)

        return manager

    return inner


def partial_frozen[**P, T, L](
    func: Callable[Concatenate[L, P], T],
) -> Callable[P, Callable[[L], T]]:
    """Like :func:`frozen` but leaves the first argument open.

    ``partial_frozen(func)(a, b)`` returns a callable awaiting the leading
    argument, e.g. a widget factory that still needs the instance.
    """

    def inner(*args: P.args, **kwargs: P.kwargs) -> Callable[[L], T]:
        def manager(val: L) -> T:
            return func(val, *args, **kwargs)

        return manager

    return inner


def debug[**P, T](func: Callable[P, T]) -> Callable[P, T]:
    """Logs the function name, arguments and result."""

    def inner(*args: P.args, **kwargs: P.kwargs) -> T:
        val = func(*args, **kwargs)

        print(
            f"\nDebug: function: {getattr(func, '__name__', '<Unknown>')}\nargs: {args}\nkwargs: {kwargs}\nresult: {val}\n\n"
        )
        return val

    return inner


def garbage_collector[**P, R](func: Callable[P, R]) -> FunctionWithExtras[P, R]:
    """Return a transparent wrapper that may later carry extra attributes."""

    @wraps(func)
    def wrapper(*args: Any, **kwargs: Any) -> R:
        return func(*args, **kwargs)

    return wrapper


def after_init[T](func: Callable[[T], None]) -> Callable[[type[T]], type[T]]:
    """Class decorator: calls ``func(self)`` right after ``__init__`` runs."""

    def decorator(cls: type[T]) -> type[T]:
        original_init = cls.__init__

        @wraps(original_init)
        def __init__(self: T, *args: Any, **kwargs: Any) -> None:
            original_init(self, *args, **kwargs)
            func(self)

        setattr(cls, "__init__", __init__)
        return cls

    return decorator


def before_init[T](func: Callable[[T], None]) -> Callable[[type[T]], type[T]]:
    """Class decorator: calls ``func(self)`` right before ``__init__`` runs.

    Useful to set up state that the real ``__init__`` (or dataclass-generated
    one) expects to already exist.
    """

    def decorator(cls: type[T]) -> type[T]:
        original_init = cls.__init__

        @wraps(original_init)
        def __init__(self: T, *args: Any, **kwargs: Any) -> None:
            func(self)
            original_init(self, *args, **kwargs)

        setattr(cls, "__init__", __init__)
        return cls

    return decorator


def after_call[**P, R](
    func: Callable[Concatenate[R, P], Any],
) -> Callable[[Callable[P, R]], Callable[P, R]]:
    """Decorator factory that runs ``func(result, *args, **kwargs)`` after the call."""

    def decorator(func2: Callable[P, R]) -> Callable[P, R]:
        @wraps(func)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            val = func2(*args, **kwargs)
            func(val, *args, **kwargs)
            return val

        return wrapper

    return decorator


@dataclass_transform()
def init_fields[T](cls: type[T]) -> type[T]:
    """Class decorator: generates ``__init__`` from the class annotations.

    Positional and keyword arguments are assigned to the annotated fields;
    fields with a class default become optional.
    """

    anotaciones = list(getattr(cls, "__annotations__", {}).keys())

    def __init__(self: T, *args: Any, **kwargs: Any):
        if len(args) > len(anotaciones):
            raise TypeError(
                f"{cls.__name__}() acepta como máximo {len(anotaciones)} "
                + f"argumentos posicionales, pero se dieron {len(args)}"
            )

        asignados = {}
        for nombre, valor in zip(anotaciones, args):
            asignados[nombre] = valor

        for nombre, valor in kwargs.items():
            if nombre in asignados:
                raise TypeError(
                    f"{cls.__name__}() recibió múltiples valores para '{nombre}'"
                )
            if nombre not in anotaciones:
                raise TypeError(
                    f"{cls.__name__}() recibió un argumento inesperado '{nombre}'"
                )
            asignados[nombre] = valor

        for campo in anotaciones:
            if campo in asignados:
                setattr(self, campo, asignados[campo])
            elif hasattr(cls, campo):
                setattr(self, campo, getattr(cls, campo))
            else:
                raise TypeError(f"Falta el argumento obligatorio: '{campo}'")

    cls.__init__ = __init__
    return cls


def Object[T](cls: type[T]) -> T:
    """Instant call of the constructor without arguments"""
    try:
        return cls()
    except TypeError:
        raise IllegalExpression("An object constructor must not accept arguments")


__all__ = [
    "after_call",
    "after_init",
    "before_init",
    "debug",
    "frozen",
    "garbage_collector",
    "init_fields",
    "intercept_method_call",
    "intercept_methods",
    "intercept_return",
    "partial_frozen",
    "Object",
]
