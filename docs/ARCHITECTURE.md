# システム設計

Python 3.12とPygame-ceを用いる。ゲームはオフラインで動作する。Pygameの入力と描画をUIに閉じ込め、移動、戦闘、進行は通常のPythonでテストできるようにする。

| 責務 | モジュールとクラス | 主な操作 |
| --- | --- | --- |
| ゲーム進行 | core.game.Game、Player、Battle、Scene | 移動、対話、ターン実行、画面切り替え |
| マップ | world.map_data.World、NPC | JSON読込、タイル通行判定、隣接NPC検索 |
| 永続化 | persistence.storage.Storage、Settings | 保存、検証付き復元、設定保存 |
| 表示・入力 | ui.app.App、ui.view.View | SDLイベントをゲーム操作に変換、論理解像度で描画 |
| 将来の学習と制作 | learning、quests、editor、interpreter、project_builder | 学習・解放判定、診断、制作ステージの統合 |

UI → Game → World の順に参照する。UIとGameの状態を永続化クラスがJSONとの境界で取り扱う。将来の戦闘機能が増えた段階でBattleをbattle配下に移す。マップ・会話はデータファイルを使い、アセットや設定の参照はカレントディレクトリから独立させる。

## データ

| 形式 | 主要フィールドと制約 |
| --- | --- |
| マップ | id、tiles（等長行、タイル記号）、start、npc（座標・台詞）、encounter（隣接セルへ進入して開始） |
| v1セーブ | version、map_id、saved_at、player（x、y、hp、mp）、met_npc、won_battle。座標・通行可否、厳密な型、HP・MPの範囲、日時、進行の整合性を検証 |
| v1設定 | version、fullscreen、resolution。解像度はアプリで提供する値から選択 |
| 将来の進行 | ゲーム進行、学習進捗、制作プロジェクトは独立したモデル。関連づけは安定したIDを使用 |
| 将来のデータ | Enemy、Spell、Lesson、Mission、Item、Questを安定したIDで参照。ユーザーの作成物と組み込みデータは別領域 |

WindowsではLOCALAPPDATA配下のCodeGrimoireを使う。Phase 1では手動1スロットを実装する。同じディレクトリの一時ファイルに書き、同期後に置換する。既存の正常なセーブはバックアップに残す。将来のバージョンを誤って上書きしない。移行は旧形式の受理、変換、現行形式の検証の順で行う。

Phase 3はv1セーブの任意項目 `learning` に、レッスンIDごとの進捗、応用、復習、お気に入り、挑戦・正答・ヒント・エラー、学習時間を保存する。旧セーブでは学習記録を既定値で補い、旅の記録と分けて扱う。

Phase 4では `map_id` から既知のマップを引き、通行可能な座標と章の条件を確認してから復元する。任意項目 `adventure` に討伐済み地域、所持金、道具、装備、取得スキル、クエスト報酬の状態を記録する。オートセーブと手動セーブは別のファイルとバックアップを使う。
