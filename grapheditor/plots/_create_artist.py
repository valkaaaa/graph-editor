"""Диспетчер отрисовки графиков.

Единственная публичная точка входа — `_create_artist(data)`.

Собирает `CreateArtistMixin` из пяти миксинов по категориям:
  - Artists2DMixin      (_artists_2d.py)       — 2D базовые + статистика
  - ArtistsNetworkMixin (_artists_network.py)  — матричные + сетевые + иерархия
  - Artists3DMixin      (_artists_3d.py)       — все 3D-графики
  - ArtistsSpecialMixin (_artists_special.py)  — радио, ML, гео, экзотика
  - ArtistsExtraMixin   (_artists_extra.py)    — 14 типов без явной ветки
                                                 в старой версии (Dot plot,
                                                 Funnel, Radar, ...)

Общая инициализация (сброс ссылок, сглаживание, выбор осей,
плагины) — здесь. Специфика рисования — в миксинах.
"""
import numpy as np

from translator import tr

from ._artists_2d import Artists2DMixin, TYPES_2D
from ._artists_network import ArtistsNetworkMixin, TYPES_NETWORK
from ._artists_3d import Artists3DMixin, TYPES_3D
from ._artists_special import ArtistsSpecialMixin, TYPES_SPECIAL
from ._artists_extra import ArtistsExtraMixin, TYPES_EXTRA


# Множество всех известных встроенных типов.
# Полезно для тестов и проверок: если тип не в этом множестве
# и не зарегистрирован плагином — он уйдёт в fallback.
_ALL_KNOWN_TYPES = (
    TYPES_2D
    | TYPES_NETWORK
    | TYPES_3D
    | TYPES_SPECIAL
    | TYPES_EXTRA
)


class CreateArtistMixin(
    Artists2DMixin,
    ArtistsNetworkMixin,
    Artists3DMixin,
    ArtistsSpecialMixin,
    ArtistsExtraMixin,
):
    """Собирает все миксины отрисовки + предоставляет _create_artist()."""

    def _create_artist(self, data):
        """Создаёт matplotlib-artist по описанию объекта.

        Parameters
        ----------
        data : dict
            Поля объекта графика (type, x, y, z, color, label, ...).
            Может содержать служебные ключи `_extra_artists` и `_cleanup` —
            они сбрасываются в начале и заполняются миксинами по ходу.

        Returns
        -------
        artist | list | None
            Один matplotlib-artist, список artist-ов или None,
            если данных недостаточно.
        """
        t = data['type']

        # ---------- Сброс старых ссылок ----------
        data['_extra_artists'] = []
        data['_cleanup'] = None

        # ---------- Опциональное сглаживание ----------
        # В оригинале было `y = self._smooth(...).tolist()`, но `y`
        # локальная — эффект терялся. Пишем в data['y'], чтобы миксины
        # видели уже сглаженные данные.
        if (self.smooth_var.get()
                and t in ("Линия", "Точечная", "Столбчатая")):
            try:
                smooth_val = self._smooth(
                    data['y'], self.settings['smooth_window'])
                if hasattr(smooth_val, 'tolist'):
                    smooth_val = smooth_val.tolist()
                data['y'] = smooth_val
            except Exception:
                pass

        # ---------- Выбор осей (base / secondary) ----------
        subplot_idx = data.get('subplot_index', 0)
        base_ax = self._get_axis(subplot_idx)

        target_ax = base_ax
        if (data.get('use_y2')
                and not hasattr(base_ax, 'get_zlim')
                and getattr(base_ax, 'name', '') != 'polar'):
            if subplot_idx not in self.axes_secondary:
                self.axes_secondary[subplot_idx] = base_ax.twinx()
                if self.dark_mode_var.get():
                    self.axes_secondary[subplot_idx].set_facecolor('#2b2b2b')
                self.axes_secondary[subplot_idx].set_ylabel(
                    tr.t('right.second_y_axis'), color='red')
            target_ax = self.axes_secondary[subplot_idx]

        # ---------- Плагины — наивысший приоритет ----------
        # ВАЖНО: getattr(..., None) is not None, а не hasattr.
        # Иначе при plugin_registry=None (например, в моках и при
        # неудачной инициализации) получаем AttributeError на каждом типе.
        registry = getattr(self, 'plugin_registry', None)
        if registry is not None and t in registry.chart_types:
            return registry.call_draw(self, target_ax, data)

        # ---------- Аннотация-текст ----------
        if t == "Текст":
            return self._draw_text(data, base_ax, target_ax)

        # ---------- Диспетчеризация по категориям ----------
        if t in TYPES_3D:
            return self._draw_3d(data, base_ax, target_ax)

        if t in TYPES_2D:
            return self._draw_2d(data, base_ax, target_ax)

        if t in TYPES_NETWORK:
            return self._draw_network(data, base_ax, target_ax)

        if t in TYPES_SPECIAL:
            return self._draw_special(data, base_ax, target_ax)

        if t in TYPES_EXTRA:
            return self._draw_extra(data, base_ax, target_ax)

        # ---------- Fallback ----------
        # Неизвестный тип (обычно — опечатка в INTERNAL_TYPES
        # или незарегистрированный плагин): простая линия.
        x = data.get('x') or []
        y = data.get('y') or []
        try:
            artist, = target_ax.plot(
                x, y,
                label=data.get('label', ''),
                color=data.get('color', 'blue'))
            return artist
        except Exception:
            return None

    # ------------------------------------------------------------------
    # АННОТАЦИЯ-ТЕКСТ
    # ------------------------------------------------------------------
    def _draw_text(self, data, base_ax, target_ax):
        """Рисует текстовую аннотацию на холсте.

        Хранение в data:
          data['text']    — сам текст
          data['x'], data['y'] — позиция (data-координаты, [x], [y])
          data['color']   — цвет текста
          data['text_size']   — размер шрифта (pt)
          data['font_family'] — имя шрифта
        """
        text = data.get('text', '')
        if not text:
            return None
        xs = data.get('x') or [0.0]
        ys = data.get('y') or [0.0]
        x = float(xs[0]) if xs else 0.0
        y = float(ys[0]) if ys else 0.0

        color = data.get('color', 'black')
        size = float(data.get('text_size', 12))
        font = data.get('font_family', 'DejaVu Sans') or 'DejaVu Sans'

        try:
            artist = target_ax.text(
                x, y, text,
                color=color,
                fontsize=size,
                fontfamily=font,
                ha='left', va='bottom',
                zorder=1000,
            )
        except Exception:
            try:
                artist = target_ax.text(
                    x, y, text, color=color,
                    fontsize=size, ha='left', va='bottom', zorder=1000)
            except Exception:
                return None
        return artist