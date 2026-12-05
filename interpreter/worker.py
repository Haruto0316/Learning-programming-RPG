"""評価を子プロセスに閉じ込め、締切とサイズ付き JSON で結果を受け取る。"""

import json
import multiprocessing
import time
from dataclasses import asdict
from multiprocessing.connection import Connection

from interpreter.evaluator import Diagnostic, Outcome, Rejected, evaluate, read_source
from interpreter.limits import apply_memory_limit
from magic.spells import FIRE_NAME, Spell

WORKER_TIMEOUT = 1.5
REPLY_LIMIT = 8192


def _worker(source: bytes, level: int, enemy_element: str, elements: tuple[str, ...] | None,
            enemy_analyzed: bool | None, outbound: Connection) -> None:
    with outbound:
        try:
            apply_memory_limit()
        except (OSError, ValueError):
            result = Outcome(error=Diagnostic("実行環境エラー", None, "メモリ上限を設定できません。", "ゲームを起動し直してください。"))
        else:
            result = evaluate(source.decode("utf-8"), level, enemy_element, elements, enemy_analyzed)
        outbound.send_bytes(json.dumps(asdict(result)).encode("ascii"))


def execute(source: str, level: int = 2, enemy_element: str = FIRE_NAME,
            elements: tuple[str, ...] | None = None, enemy_analyzed: bool | None = None) -> Outcome:
    try:
        raw = read_source(source)
    except Rejected as error:
        return Outcome(error=error.diagnostic)

    try:
        data = bounded_request(_worker, (raw, level, enemy_element, elements, enemy_analyzed))
        return Outcome(
            output=data["output"],
            spells=tuple(Spell(**row) for row in data["spells"]),
            error=Diagnostic(**data["error"]) if data["error"] is not None else None,
            spell_level=data["spell_level"],
            variable_power=data["variable_power"],
            features=tuple(data["features"]),
            analyzes_enemy=data["analyzes_enemy"],
            function_count=data["function_count"],
            repeated_calculation_line=data["repeated_calculation_line"],
        )
    except TimeoutError:
        return Outcome(error=Diagnostic("実行制限", None, "実行時間の上限を超えました。", "文や式を減らしてください。"))
    except (OSError, EOFError, ValueError):
        return Outcome(error=Diagnostic("実行環境エラー", None, "評価ワーカーから結果を受け取れませんでした。", "ゲームを起動し直してください。"))


def bounded_request(target, args: tuple, *, reply_limit: int = REPLY_LIMIT) -> dict:
    context = multiprocessing.get_context("spawn")
    inbound, outbound = context.Pipe(duplex=False)
    process = context.Process(target=target, args=(*args, outbound), daemon=True)
    deadline = time.monotonic() + WORKER_TIMEOUT
    try:
        with inbound, outbound:
            process.start()
            outbound.close()
            if not inbound.poll(max(0, deadline - time.monotonic())):
                raise TimeoutError
            return json.loads(inbound.recv_bytes(reply_limit))
    finally:
        if process.pid is not None:
            process.join(0.03)
            if process.is_alive():
                process.kill()
                process.join()
        process.close()
