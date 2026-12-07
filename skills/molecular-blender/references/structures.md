# 分子の構造を得て Blender 部品にする

## 何の構造が必要かを決める

まず図で示す対象を、生物種・タンパク質名とアイソフォーム・コンストラクトの残基範囲・相手分子・結合状態で特定する。例えば「ヒト KIF5C の頭の形」と「微小管上で前後の頭がどちらを向くか」では必要な座標が違う。後者にはチューブリンとの複合体を優先する。

| 欲しい形 | 使うデータ・ツール | 採用前に確認すること |
| --- | --- | --- |
| 結合界面、二量体、ヌクレオチド状態 | PDB の実験構造、必要なら biological assembly | 原著とエントリで生物種、鎖、未解像部位、結合相手、測定法と分解能を照合 |
| 対象配列そのものの折り畳み | AlphaFold DB の公開予測 | アイソフォームと配列範囲、局所信頼度 pLDDT、ドメイン間の相対位置の予測誤差 PAE |
| 公開予測にないコンストラクトや複合体 | 手元のアラインメントから ColabFold | 実験で使う配列と鎖の数。複合体では界面をまたぐ PAE、ipTM、複数モデルでの配置の一致 |
| 柔軟なタグの長さ、任意長の DNA リンカー | PeptideBuilder の代表配座、または既存の理想 B-DNA 生成器 | どの角度・長さを仮定したか。ビオチン、結合相手、DNA 配列固有の湾曲など別途モデル化が必要な部分 |

## 検索と取得

SKILL.md で案内したスキルの絶対パスを SKILL_DIR に設定し、作業先で実行する。`work` は対象の発表の作業フォルダに合わせる。各コマンドの出力先は新規ディレクトリ。以前の取得結果は再利用できる。

```zsh
s="$SKILL_DIR/scripts/structures.py"
work="$PWD/structure-work"
uv run "$s" search --accession O60282 --limit 10  # ヒト KIF5C
uv run "$s" search --text 'kinesin AND microtubule' --limit 10
uv run "$s" pdb 9L7M "$work/9L7M"                 # 微小管結合 KIF5B を鋳型とする例
uv run "$s" inspect "$work/9L7M/model.cif"
```

検索結果からタイトルだけで決めず、実験条件と分子の内訳をエントリで確認する。9L7M の頭部は著者鎖 K、mmCIF のラベル鎖 E に相当する。KIF5C 用に流用する場合は KIF5B 由来の鋳型と明示する。集合体が必要なら、エントリで assembly 番号を確かめて `pdb 1BNA "$work/1BNA-assembly1" --assembly 1` のように取得する。取得元・日時・SHA-256・座標にある鎖と残基数を `source.json` に記録する。既存の PDB/mmCIF も `inspect` に直接渡せる。末端番号の間には未解像残基がありうる。[9L7M](https://www.rcsb.org/structure/9L7M)・[PDBe API](https://www.ebi.ac.uk/pdbe/pdbe-rest-api)・[RCSB 座標配布](https://www.rcsb.org/docs/programmatic-access/file-download-services)

```zsh
uv run "$s" afdb O60282
uv run "$s" afdb O60282 "$work/AF-KIF5C" --model-id AF-O60282-F1
```

最初のコマンドでモデル ID、残基範囲、版を比較し、選んだモデルの座標と、公開されていれば PAE を保存する。予測した単量体の形から、固定端とガラスの角度や二つの頭の結合位置を決めるには別の根拠を要する。取得時に 403 などが返った場合は、モデルの有無と配信エラーを区別し、どこまで取得できたかを報告する。[AlphaFold DB のモデルと信頼度](https://alphafold.ebi.ac.uk/faq)

## 必要な構造を生成する

**立体構造予測**には `colabfold_batch` とモデル重みが使える計算環境を選ぶ。`query.a3m` は対象コンストラクトの多重配列アラインメント。実験用の欠失・置換・タグを反映した入力を使う。次のコマンドはローカル A3M をそのまま渡す。複合体なら ColabFold 形式の複合体 A3M と `alphafold2_multimer_v3` を指定する。配列から MSA を作る段階で外部サービスを使う場合は、未公開配列の送信可否を確認する。

```zsh
uv run "$s" predict query.a3m "$work/construct-prediction" --model-type alphafold2_ptm
```

アラインメント、コマンド、ColabFold の結果フォルダ（設定・ログ・各モデル）、第一候補の座標とスコアへの参照を保存する。座標ファイルを次節の `surface` に渡す前に、入力配列との対応、関心部位の pLDDT、PAE を確認する。低信頼のリンカーや、相互位置の不確かなドメインを示すときは、その部分と配置の仮定をキャプションに明記する。[ColabFold](https://github.com/sokrypton/ColabFold)

**タグの代表配座**だけが必要なら、PeptideBuilder でその場で理想化した原子座標を作れる。下は未修飾 AviTag 15 残基を一定の主鎖二面角で伸ばした例。固定ガラス上での実際の配座、ビオチン化リシンの側鎖、アビジンとの結合配置はこの計算の範囲外。`--pose helix` は理想ヘリックスを意図して描くときに使う。[PeptideBuilder](https://github.com/clauswilke/PeptideBuilder)

```zsh
uv run "$s" peptide GLNDIFEAQKIEWHE "$work/avitag-extended" --pose extended
uv run "$s" inspect "$work/avitag-extended/model.pdb"
```

DNA の塩基・溝の詳細には実験構造 1BNA、任意長の模式部品には元のスキルの `DNA_BP` と `duplex.py` を使う。理想 B-DNA 部品のらせんは幾何モデルとして生成される。

## 表面化と検証

```zsh
uv run "$s" surface "$work/9L7M/model.cif" "$work/head" --chain K
blender -b --factory-startup -Y --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/structure_asset.py" -- "$work/head" "$work/head.blend" --name 'KIF5B head • 9L7M K'
```

`--chain` は著者鎖。既定はモデル番号 1。必要に応じて `--model` と `--residues 7 324` を指定する。ポリマーの座標がある重原子を使い、各残基・原子の最初の配座を採用する。水、遊離ヌクレオチド、他鎖の固定分子はこの部品には含まれない。Å を nm に換算し、ガウス平滑化・等値面でメッシュを作る。表面の細かさはボクセル幅と平滑化に依存する。この表面は実験の電子密度マップそのものではない。

Blender では File → Append → Object から読み込む。1 Blender 単位＝1 nm。元の原点と向きを保持するため、同じ複合体から切り出した鎖どうしの相対配置が保たれる。異なる構造を組み合わせる場合は共通残基で重ね合わせ、対応残基と RMSD を記録する。実寸は `source.json` の `extent_nm` と Blender の Dimensions を同じ向きで比較する。採用した構造・鎖・残基・単位・根拠を部品と一緒に保管し、補った形、ガラスへの配置、アニメーションの軌道をそのつど明記する。

### 部品をスケールバー付きのスライド図にする

単一の nm アセットを開き、次のコマンドで平行投影のカメラ、照明、編集可能なバーと文字を配置する。指定した幅と高さの透過 PNG と、同じ名前の .blend ができる。元の +Z が画面の右、+Y が上。別の視点が必要なら、作業コピーで分子の向きを調整する。バーの色は明るいスライド背景用。`--bar-nm` は分子の大きさに合わせて決める。

```sh
blender -b --factory-startup -Y "$work/head.blend" --python-exit-code 1 \
  -P "$SKILL_DIR/scripts/figure.py" -- "$work/head-slide.blend" --bar-nm 5 --width 1440 --height 1200
```
