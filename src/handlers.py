import asyncio
import re
import traceback

import kittens.tui.handler
import kittens.tui.loop
import kittens.tui.operations
import kitty.key_encoding

import ansies
import configuration
import kittrans_exception
import string_utils
import version

GENERAL_WIDTH = 96

def print_title(self):
    self.print(
        f' {ansies.BOLD}Kittrans{ansies.RESET}'
        + f' v{version.KITTRANS_VERSION_MAJOR}.{version.KITTRANS_VERSION_MINOR}.{version.KITTRANS_VERSION_PATCH}'
        + f'{'-' + version.KITTRANS_VERSION_SUFFIX if version.KITTRANS_VERSION_SUFFIX else ''}'
    )
    self.print('=' * min(GENERAL_WIDTH, self.screen_size.cols))
    self.print()

class TranslationHandler(kittens.tui.handler.Handler):
    PAGER_MARGIN_BLOCK = 10

    def __init__(self, text: str, context: str = ''):
        super().__init__()

        self.text = text
        self.context = context

    def initialize(self):
        self.cmd.set_cursor_visible(False)

        self.translation = ''
        self.pager = string_utils.Pager('')
        self.source = 'auto'
        self.target = 'undefined'

        self.error = None
        self.show_traceback = False

        self.config = {}

        indent = ' ' * (2 if self.screen_size.cols > 4 * 2 + 1 else 0)

        print_title(self)
        self.print(indent + 'Processing...')
        self.asyncio_loop.create_task(self.run_translation())

    async def run_translation(self):
        await asyncio.sleep(0)

        try:
            self.config = configuration.load_config()

            self.target = self.config.get('target', 'zh-Hans')

            provider = configuration.load_provider(self.config)

            self.translation, self.source = provider.translate(
                text=self.text,
                target=self.target,
                source=self.config.get('source', 'auto'),
                context=self.context
            )
        except Exception as error:
            self.error = error

        self.draw()

    def print_title(self):
        self.print(
            f' {ansies.BOLD}Kittrans{ansies.RESET}'
            + f' v{version.KITTRANS_VERSION_MAJOR}.{version.KITTRANS_VERSION_MINOR}.{version.KITTRANS_VERSION_PATCH}'
            + f'{'-' + version.KITTRANS_VERSION_SUFFIX if version.KITTRANS_VERSION_SUFFIX else ''}'
        )
        self.print('=' * min(GENERAL_WIDTH, self.screen_size.cols))
        self.print()

    @kittens.tui.handler.Handler.atomic_update
    def draw(self):
        self.cmd.clear_screen()

        if not self.error:
            print_title(self)

            indent_size = 4 if self.screen_size.cols > 4 * 2 + 1 else 0
            title_indent = ' ' * (indent_size // 2)
            max_width = max(1, min(GENERAL_WIDTH - indent_size * 2, self.screen_size.cols - indent_size * 2 - 1))
            self.pager.max_rows = max(1, self.screen_size.rows - self.PAGER_MARGIN_BLOCK)

            text = '\n'.join(string_utils.wrap_text(self.text, max_width, indent_size))
            translation = '\n'.join(string_utils.wrap_text(self.translation, max_width, indent_size))

            content = f'{title_indent}{ansies.BOLD}Origin text {ansies.RESET}({self.source}):\n\n'
            content += f'{ansies.YELLOW}{text}{ansies.RESET}\n\n\n'
            content += f'{title_indent}{ansies.BOLD}Translation {ansies.RESET}({self.target}):\n\n'
            content += f'{ansies.CYAN}{translation}{ansies.RESET}'
            self.pager.content = content
            self.pager.clip_row()

            self.print('\r\n'.join(self.pager.get_view()) + ansies.RESET)

            lines_left = self.pager.rows() - self.pager.max_rows - self.pager.row

            if lines_left > 0:
                self.print(
                    ansies.BOLD
                    + f'... {lines_left} line{'s' if lines_left > 1 else ''} left'
                    + ansies.RESET,
                    end='\r\n\n'
                )
            else:
                self.print(end='\r\n\n')

            if content.count('\n') + 1 > self.pager.max_rows:
                status_bar = (
                    f'At line {
                        string_utils.pad(
                            str(self.pager.row + 1),
                            len(str(self.pager.rows() - self.pager.max_rows + 1)),
                            '0',
                            ansies.DIM,
                            ansies.RESET
                        )
                    }, '
                    + f'{
                        string_utils.pad(
                            str(round(self.pager.progress() * 100)),
                            3,
                            '0',
                            ansies.DIM,
                            ansies.RESET
                        )
                    }%'
                )

                status_bar_part_2 = (
                    ' | '
                    + self.config.get('provider', 'providers.microsoft')
                    + ' | '
                    + f'{ansies.YELLOW}Origin text{ansies.RESET}, {ansies.CYAN}Translation{ansies.RESET}'
                )

                if len(string_utils.ANSI_SGR_RE.sub('', status_bar + status_bar_part_2)) <= self.screen_size.cols:
                    status_bar += status_bar_part_2

                self.print(status_bar)

                key_tip = (
                    f'{ansies.BOLD}[PageUp]{ansies.RESET}{ansies.DIM}: scroll up'
                    + f' | {ansies.BOLD}[PageDown]{ansies.RESET}{ansies.DIM}: scroll down'
                )

                key_tip_part_2 = (
                    f' | {ansies.BOLD}[↑]{ansies.RESET}{ansies.DIM}: scroll up one line'
                    + f' | {ansies.BOLD}[↓]{ansies.RESET}{ansies.DIM}: scroll down one line'
                )

                if len(string_utils.ANSI_SGR_RE.sub('', key_tip + key_tip_part_2)) <= self.screen_size.cols:
                    key_tip += key_tip_part_2

                self.print(ansies.DIM + key_tip + ansies.RESET, end='\r\n\n')
            else:
                status_bar = (
                    self.config.get('provider', 'providers.microsoft')
                    + ' | '
                    + f'{ansies.YELLOW}Origin text{ansies.RESET}, {ansies.CYAN}Translation{ansies.RESET}'
                )

                self.print('\r\n' + status_bar, end='\r\n\n')

        else:
            if isinstance(self.error, kittrans_exception.KittransError):
                self.print(f'{ansies.RED}[×] ', end='')
            else:
                self.print(f'{ansies.RED}[×] {type(self.error).__name__}: ', end='')

            self.print('\r\n'.join(string_utils.wrap_text(str(self.error), self.screen_size.cols - 1)))
            self.print()

            if self.show_traceback:
                self.print('Traceback:')
                self.print(
                    ''.join(
                        traceback.format_list(traceback.extract_tb(self.error.__traceback__))
                    ).replace('\n', '\r\n')
                )

            self.print(
                f'{ansies.DIM}{ansies.YELLOW}Press '
                + f'{ansies.BOLD}[m]{ansies.UNSET_BOLD_AND_DIM}{ansies.DIM}'
                + f' to {'hide' if self.show_traceback else 'show'} traceback{ansies.RESET}',
                end='\r\n\n'
            )

        self.print(
            f'{ansies.ITALIC}{ansies.DIM}Press '
            + f'{ansies.RESET}{ansies.BOLD}{ansies.DIM}[Esc]{ansies.RESET}{ansies.ITALIC}{ansies.DIM}'
            + f' or {ansies.RESET}{ansies.BOLD}{ansies.DIM}[Q]{ansies.RESET}{ansies.ITALIC}{ansies.DIM}'
            + f' to quit{ansies.RESET}'
        )

    def on_key(self, key_event):
        if (
            key_event.key in ('ESCAPE', 'q')
            and key_event.type == kitty.key_encoding.EventType.RELEASE
            or key_event.key in ('c', 'd')
            and key_event.type == kitty.key_encoding.EventType.RELEASE
            and key_event.ctrl
        ):
            self.quit_loop(0)
            return

        if not self.error:
            if key_event.type not in (kitty.key_encoding.EventType.PRESS, kitty.key_encoding.EventType.REPEAT):
                return

            if key_event.key == 'PAGE_UP': self.pager.page_up()
            elif key_event.key == 'PAGE_DOWN': self.pager.page_down()
            elif key_event.key == 'UP': self.pager.page_up(1)
            elif key_event.key == 'DOWN': self.pager.page_down(1)

            self.draw()
        else:
            if key_event.key == 'm':
                self.show_traceback = not self.show_traceback
                self.draw()

    def on_resize(self, new_size):
        self.draw()

class ScreenshotHandler(kittens.tui.handler.Handler):
    PAGER_MARGIN_TOP = 5
    PAGER_MARGIN_BLOCK = PAGER_MARGIN_TOP + 7
    RESULT_TRANSLATE = 2

    @staticmethod
    def extract_sgr(text: str) -> str:
        return string_utils.ANSI_RE.sub(
            lambda match: (
                match.group(0)
                if string_utils.ANSI_SGR_RE.fullmatch(match.group(0))
                else ''
            ),
            text
        )

    @staticmethod
    def apply_sgr_reverse(reverse: bool, sgr: str) -> bool:
        params = sgr[2:-1]
        if not params: return False

        for param in params.split(';'):
            if not param:
                reverse = False
                continue
            if ':' in param:
                continue

            try:
                code = int(param)
            except ValueError:
                continue

            if code == 0:
                reverse = False
            elif code == 7:
                reverse = True
            elif code == 27:
                reverse = False

        return reverse

    def __init__(self, screen, raw):
        super().__init__()

        self.mouse_tracking = kittens.tui.operations.MouseTracking.buttons_and_drag

        self.screen = screen
        self.raw = raw

        self.selected_text = None
        self.raw_lines = self.extract_sgr(raw).replace('\r\n', '\n').split('\n')
        self.lines = [string_utils.ANSI_SGR_RE.sub('', line) for line in self.raw_lines]

        self.anchor = None
        self.cursor = (0, 0)
        self.mouse_anchor = None

    def initialize(self):
        self.cmd.set_cursor_visible(False)

        self.pager = string_utils.Pager(self.screen)

        self.draw()

    def render_segment(self, text, offset, start, end, reverse):
        if not text: return ''

        selected_start = max(start - offset, 0)
        selected_end = min(end - offset, len(text))
        if selected_start >= selected_end: return text

        return (
            text[:selected_start]
            + ansies.INVERSE
            + text[selected_start:selected_end]
            + ('' if reverse else ansies.UNSET_INVERSE)
            + text[selected_end:]
        )

    def render_line(self, row_index, raw_line):
        selected_range = self.row_selected_range(row_index)
        if selected_range is None: return raw_line

        start, end = selected_range
        rendered = []
        visible_index = 0
        reverse = False
        last = 0

        for match in string_utils.ANSI_SGR_RE.finditer(raw_line):
            rendered.append(
                self.render_segment(
                    raw_line[last:match.start()],
                    visible_index,
                    start,
                    end,
                    reverse
                )
            )
            visible_index += match.start() - last

            sgr = match.group(0)
            rendered.append(sgr)
            reverse = self.apply_sgr_reverse(reverse, sgr)
            last = match.end()

        rendered.append(
            self.render_segment(
                raw_line[last:],
                visible_index,
                start,
                end,
                reverse
            )
        )

        return ''.join(rendered)

    @kittens.tui.handler.Handler.atomic_update
    def draw(self):
        self.cmd.clear_screen()

        print_title(self)
        self.print(
            f'{ansies.BOLD}{ansies.GREEN}-- Screenshot --{ansies.RESET}'
            + f'{ansies.ITALIC}{ansies.DIM} Select and '
            + f'{ansies.RESET}{ansies.BOLD}{ansies.DIM}[Enter]'
            + f'{ansies.RESET}{ansies.ITALIC}{ansies.DIM} to translate selection{ansies.RESET}',
            end='\r\n\n'
        )

        self.pager.max_rows = max(1, self.screen_size.rows - self.PAGER_MARGIN_BLOCK)
        self.pager.clip_row()

        view = self.raw_lines[self.pager.row:self.pager.row + self.pager.max_rows]
        view.extend([''] * (self.pager.max_rows - len(view)))
        rendered = [
            self.render_line(self.pager.row + index, line)
            for index, line in enumerate(view)
        ]

        self.print('\r\n'.join(rendered) + ansies.RESET)

        lines_left = self.pager.rows() - self.pager.max_rows - self.pager.row

        if lines_left > 0:
            self.print(
                ansies.BOLD
                + f'... {lines_left} line{'s' if lines_left > 1 else ''} left'
                + ansies.RESET,
                end='\r\n\n'
            )
        else:
            self.print(end='\r\n\n')

        status_bar = (
            f'At line {
                string_utils.pad(
                    str(self.pager.row + 1),
                    len(str(self.pager.rows() - self.pager.max_rows + 1)),
                    '0',
                    ansies.DIM,
                    ansies.RESET
                )
            }, '
            + f'{
                string_utils.pad(
                    str(round(self.pager.progress() * 100)),
                    3,
                    '0',
                    ansies.DIM,
                    ansies.RESET
                )
            }%'
        )

        self.print(status_bar)

        key_tip = (
            f'{ansies.BOLD}[PageUp]{ansies.RESET}{ansies.DIM}: scroll up'
            + f' | {ansies.BOLD}[PageDown]{ansies.RESET}{ansies.DIM}: scroll down'
        )

        key_tip_part_2 = (
            f' | {ansies.BOLD}[↑]{ansies.RESET}{ansies.DIM}: scroll up one line'
            + f' | {ansies.BOLD}[↓]{ansies.RESET}{ansies.DIM}: scroll down one line'
        )

        if len(string_utils.ANSI_SGR_RE.sub('', key_tip + key_tip_part_2)) <= self.screen_size.cols:
            key_tip += key_tip_part_2

        self.print(ansies.DIM + key_tip + ansies.RESET, end='\r\n\n')

        self.print(
            f'{ansies.ITALIC}{ansies.DIM}Press '
            + f'{ansies.RESET}{ansies.BOLD}{ansies.DIM}[Esc]{ansies.RESET}{ansies.ITALIC}{ansies.DIM}'
            + f' or {ansies.RESET}{ansies.BOLD}{ansies.DIM}[Q]{ansies.RESET}{ansies.ITALIC}{ansies.DIM}'
            + f' to quit{ansies.RESET}'
        )

    def get_selection_range(self):
        if self.anchor is None: return None

        start, end = sorted((self.anchor, self.cursor))
        if start == end: return None

        return start, end

    def get_selected_text(self):
        selection = self.get_selection_range()
        if selection is None: return ''

        (start_row, start_col), (end_row, end_col) = selection
        start_col = max(0, min(start_col, len(self.lines[start_row])))
        end_col = max(0, min(end_col, len(self.lines[end_row])))

        if start_row == end_row:
            return self.lines[start_row][start_col:end_col]

        selected = [self.lines[start_row][start_col:]]
        selected.extend(self.lines[start_row + 1:end_row])
        selected.append(self.lines[end_row][:end_col])
        return '\n'.join(selected)

    def row_selected_range(self, row_index):
        selection = self.get_selection_range()
        if selection is None: return None

        (start_row, start_col), (end_row, end_col) = selection
        if row_index < start_row or row_index > end_row: return None

        start = start_col if row_index == start_row else 0
        end = end_col if row_index == end_row else len(self.lines[row_index])
        if start >= end: return None

        return start, end

    def ensure_cursor_visible(self):
        row = self.cursor[0]
        if row < self.pager.row:
            self.pager.row = row
        elif row >= self.pager.row + self.pager.max_rows:
            self.pager.row = row - self.pager.max_rows + 1

    def cell_to_char_index(self, line, cell_x):
        if cell_x <= 0: return 0

        width = 0
        for index, char in enumerate(line):
            char_width = string_utils.char_width_of(char)
            if cell_x < width + char_width:
                return index
            width += char_width

        return len(line)

    def cell_to_position(self, cell_x, cell_y):
        y = cell_y - self.PAGER_MARGIN_TOP
        if y < 0:
            self.pager.page_up(1)
            y = 0
        elif y >= self.pager.max_rows:
            self.pager.page_down(1)
            y = self.pager.max_rows - 1

        row = max(0, min(self.pager.row + y, len(self.lines) - 1))
        col = self.cell_to_char_index(self.lines[row], cell_x)
        return row, col

    def on_key(self, key_event):
        if (
            key_event.key in ('ESCAPE', 'q')
            and key_event.type == kitty.key_encoding.EventType.RELEASE
            or key_event.key in ('c', 'd')
            and key_event.type == kitty.key_encoding.EventType.RELEASE
            and key_event.ctrl
        ):
            self.quit_loop(0)
            return

        if key_event.type not in (kitty.key_encoding.EventType.PRESS, kitty.key_encoding.EventType.REPEAT):
            return

        if key_event.key == 'ENTER':
            selected = self.get_selected_text().strip('\n')
            self.selected_text = selected if selected.strip() else self.screen
            self.quit_loop(self.RESULT_TRANSLATE)
            return

        if key_event.key == 'PAGE_UP': self.pager.page_up(); self.draw()
        elif key_event.key == 'PAGE_DOWN': self.pager.page_down(); self.draw()
        elif key_event.key == 'UP': self.pager.page_up(1); self.draw()
        elif key_event.key == 'DOWN': self.pager.page_down(1); self.draw()

    def on_mouse_event(self, mouse_event):
        event_type = kittens.tui.loop.EventType
        mouse_button = kittens.tui.loop.MouseButton

        if mouse_event.type is event_type.PRESS and mouse_event.buttons == mouse_button.LEFT:
            self.mouse_anchor = self.cell_to_position(mouse_event.cell_x, mouse_event.cell_y)
            row, col = self.mouse_anchor
            self.anchor = (row, col)
            self.cursor = (row, col)
            self.draw()
        elif mouse_event.type is event_type.PRESS and mouse_event.buttons == mouse_button.WHEEL_UP:
            self.pager.page_up(3)

            if self.mouse_anchor is not None:
                row, col = self.cell_to_position(mouse_event.cell_x, mouse_event.cell_y)
                self.cursor = (row, col)

            self.draw()
        elif mouse_event.type is event_type.PRESS and mouse_event.buttons == mouse_button.WHEEL_DOWN:
            self.pager.page_down(3)

            if self.mouse_anchor is not None:
                row, col = self.cell_to_position(mouse_event.cell_x, mouse_event.cell_y)
                self.cursor = (row, col)

            self.draw()
        elif (
            mouse_event.type is event_type.MOVE
            and self.mouse_anchor is not None
            and mouse_event.buttons == mouse_button.LEFT
        ):
            target = self.cell_to_position(mouse_event.cell_x, mouse_event.cell_y)
            anchor_row, anchor_col = self.mouse_anchor
            target_row, target_col = target

            if target < self.mouse_anchor:
                end = (anchor_row, min(anchor_col + 1, len(self.lines[anchor_row])))
                self.anchor = end
                self.cursor = target
            else:
                end = (target_row, min(target_col + 1, len(self.lines[target_row])))
                self.anchor = (anchor_row, anchor_col)
                self.cursor = end

            self.ensure_cursor_visible()
            self.draw()
        elif mouse_event.type is event_type.RELEASE:
            self.mouse_anchor = None

    def on_resize(self, new_size):
        self.draw()
