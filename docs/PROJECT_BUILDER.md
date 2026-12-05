# RPG制作モード設計

制作領域はユーザーデータ以下に分離する。プロジェクトのマニフェストは project_id、template_version、modules、mission_results、revision を保持する。各ミッションに前提、物語、学習目標、初期コード、段階ヒント、解答例、報酬、テストと機能IDを定義する。

| 段階 | モジュール契約の例 |
| --- | --- |
| 文字表示 | `presentation.py: title() -> str` |
| テキストRPG | `combat.py: damage(hp: int, amount: int) -> int` |
| 記録 | `savegame.py: encode(state: dict) -> str`、`decode(text: str) -> dict` |
| 2D RPG | `world.py: can_move(x: int, y: int) -> bool` と `main.py: main() -> None` |

ミッションの合格コードをステージングし、対象契約の単体ケースと隣接モジュールの統合ケースを通してから現行リビジョンに反映する。失敗時は編集稿と診断を保持する。初期テンプレートの仮実装を機能IDで追跡し、完全クリア判定で残存を拒否する。ファイルと履歴はエディタと進捗画面に出す。

Phase 5は許可された部分集合で安全なプレビューを提供する。独立プロジェクトはコード、再配布可能な素材、データ、設定、依存、手順、テスト、ライセンス、ビルド用スクリプトをローカルZIPに含める。任意コードのビルドは手動手順とする。完全クリアは物語と全必須ミッション、仮実装ゼロ、受入テストと独立起動、エンディング到達を条件とする。

## Phase 5 テキストRPG初版

- `title()`、`damage(hp, amount)`、`battle_result(hero_hp, enemy_hp)`、`experience(current, wins)`、`item_count(name)`、`heal(hp, amount, maximum)`、`level_for(exp)`、`Enemy(name, hp)`、`Player(name, hp, attack)`、`Item(name, recovery)`、`Spell(name, power, cost)`、`NPC(name, line)`、`Quest(title, target)` を実装する。制作画面で下書き、直近4件の保存履歴、最新合格コード、完成状況を管理する。
- ミッションごとの境界値テストに加えて、防御、薬草での回復、攻撃、勝利後のレベルアップを統合テストする。どちらかで失敗したコードは下書きとして保存し、最新合格コードを保つ。
- 制作用ワーカーが許可したASTの構文を評価する。式の計算と資源制限は戦闘評価器と共通で、計算には `min()` と `max()`、途中の値の確認には `print()` を使える。実行中にエラーが起きた場合は、それまでの表示を出力欄に残す。プレビューはゲームのHP進行を表示する。
- 全14課題の合格後、同じ検証を通してから独立したテキストRPGを書き出す。ZIPにはソース、単体・統合テスト、起動手順、依存の情報、配布条件に関する案内、Python用配布アーカイブを作るスクリプトを含める。ゲーム内容の更新時は、新しい版の保存先に空のプロジェクトを用意する。
- 制作画面におすすめの章と、編集を始めるためのレッスンを表示する。習った書き方は前の制作課題でも使える。開発時の動作確認には[模範解答](DEVELOPER_ANSWERS.md)を使う。

## 第7章 ファイル間の連携

`spell_damage.py` で `combat.py` の `damage()` を呼び出す。単体テストは共通の計算を使って残りHPを確かめ、戦闘の統合テストでは制作プロジェクトの `combat.py` とつないで確認する。制作画面で読み込めるのは、この課題で指定した関数だけ。
