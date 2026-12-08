"""Mixin de compatibilidad para acceso ORM y por índice/clave en plantillas Jinja2."""


class TupleCompatMixin:
    """Permite leer columnas como atributo (obj.nombre), índice (obj[1]) o clave (obj['nombre'])."""

    _column_order: tuple[str, ...] = ()

    def __getitem__(self, key):
        if isinstance(key, int):
            return getattr(self, self._column_order[key])
        if isinstance(key, str) and hasattr(self, key):
            return getattr(self, key)
        raise KeyError(key)

    def __len__(self) -> int:
        return len(self._column_order)
