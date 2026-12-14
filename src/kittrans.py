import os
import select
import sys

import kittens.tui.handler
import kittens.tui.loop
import kitty.boss
import kitty.utils

import handlers
import string_utils

def read_stdin(timeout: float = 0.5) -> str:
    fd = sys.stdin.fileno()

    ready, _, _ = select.select([fd], [], [], timeout)
    if not ready:
        return ''

    screen_size = kitty.utils.screen_size_function()()
    data = os.read(fd, max(4096, screen_size.cols * screen_size.rows * 4)).decode('utf-8')

    return data

def main(args: list[str]) -> str:
    text = text = args[1] if len(args) > 1 else ''
    raw = read_stdin().strip('\n')
    context = string_utils.ANSI_RE.sub('', raw)

    empty_selection = not text.strip() or text == '@selection'

    if empty_selection:
        handler = handlers.ScreenshotHandler(context, raw)

        while True:
            loop = kittens.tui.loop.Loop()
            loop.loop(handler)

            if (
                isinstance(handler, handlers.ScreenshotHandler)
                and loop.return_code == handler.RESULT_TRANSLATE
                and handler.selected_text is not None
            ):
                handler = handlers.TranslationHandler(handler.selected_text, context)
            elif isinstance(handler, handlers.TranslationHandler):
                handler = handlers.ScreenshotHandler(context, raw)
            else:
                break
    else:
        handler = handlers.TranslationHandler(text, context)
        kittens.tui.loop.Loop().loop(handler)

    return ''

@kittens.tui.handler.result_handler(type_of_input='ansi')
def handle_result(
    args: list[str],
    answer: str,
    target_window_id: int,
    boss: kitty.boss.Boss
) -> None:
    pass
