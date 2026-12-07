---
name: molecular-blender
description: 微小管・キネシン滑走系や DNA の縮尺付き研究図、Blender 部品、滑走動画を作る。PDB 実験構造と AlphaFold DB の予測を検索・取得し、鎖の選択、ColabFold 予測、ペプチド配座の生成、nm 単位の表面化を行う。
---

目的の図で何を示すかを先に決める。微小管への結合面には結合相手を含む構造、特定コンストラクトの折り畳みにはその配列、説明用の DNA リンカーには指定塩基対数を使う。公開座標、別アイソフォームの鋳型、理想配座、手で付けた運動を図の説明に明記する。

このファイルを実際に読み込んだディレクトリの絶対パスを `SKILL_DIR` に設定する。コマンドは結果を置く作業ディレクトリから実行する。座標処理には uv と curl、部品の保存と描画には Blender CLI が必要。映像の例は ffmpeg を使う。

## 個別の構造から Blender 部品を作る

[構造の取得・予測・Blender 部品化](references/structures.md) を参照。検索、実験構造の鎖・残基の指定、AlphaFold DB からの取得、ローカル ColabFold と理想ペプチドの生成、実寸の検査、個別アセットのスケールバー付き透過 PNG と編集用シーンの保存を扱う。出力の .blend は File → Append → Object から読み込める。原子座標から作った部品は元の座標系を保持する。1 Blender 単位は 1 nm。

## 滑走系と DNA のテンプレートを作る

新しい出力先と座標フォルダを用意する。基本の滑走系は 13 本の原線維に 3J8Y のチューブリンとモーター頭部を使う。二つ目の頭部、柄、固定法、歩行の軌道は説明用。1BNA は結晶中の 12 bp の二重鎖に使う。[PDB 3J8Y](https://www.rcsb.org/structure/3J8Y)・[PDB 1BNA](https://www.rcsb.org/structure/1BNA)

```sh
script="$SKILL_DIR/scripts"
export MOLECULE_OUTPUT="$PWD/figures"
export MOLECULE_DATA="$PWD/template-input"
mkdir -p "$MOLECULE_OUTPUT" "$MOLECULE_DATA/coordinates"
for id in 3J8Y 1BNA; do
  curl -fLsS "https://files.rcsb.org/download/$id.pdb" -o "$MOLECULE_DATA/coordinates/$id.pdb" || exit 1
done
uv run "$script/surfaces.py"
blender -b --factory-startup -Y --python-exit-code 1 -P "$script/build.py"
```

`Gliding.blend` に滑走系と「Motor contact」の接写カメラ、`DNA.blend` に実験座標の二重鎖ができる。以下で 42 bp の理想 B-DNA と、二本の微小管の間に置く説明用の架橋を生成できる。理想鎖は 1 段 0.34 nm、1 回転 10.5 bp。鎖の軸は局所 +X。塩基対中心間の全長は (bp − 1) × 0.34 nm。

```sh
export DNA_BP=42
blender -b --factory-startup -Y --python-exit-code 1 -P "$script/duplex.py"
blender -b --factory-startup -Y --python-exit-code 1 -P "$script/bridge.py"
```

## 研究発表用に書き出す

```sh
blender -b --factory-startup -Y "$MOLECULE_OUTPUT/Gliding.blend" --python-exit-code 1 -P "$script/render.py" -- "$MOLECULE_OUTPUT/contact.png" --camera 'Motor contact' --frame 49 --width 2560
```

連番は空のディレクトリに `--frames` を指定して描画する。既定は 1〜97 フレーム。接写で歩行を見るときはモーターの足場を固定し、微小管が頭部の歩行と逆向きに進むことを確認する。フレーム数と表示速度はアニメーション設定。

```sh
blender -b --factory-startup -Y "$MOLECULE_OUTPUT/Gliding.blend" --python-exit-code 1 -P "$script/render.py" -- "$MOLECULE_OUTPUT/frames/glide_" --frames --width 1280 --samples 12
ffmpeg -framerate 24 -start_number 1 -i "$MOLECULE_OUTPUT/frames/glide_%04d.png" -c:v libx264 -crf 17 -pix_fmt yuv420p -movflags +faststart "$MOLECULE_OUTPUT/gliding.mp4"
```

平行投影で横幅 W px、カメラの Ortho Scale が S nm なら、長さ L nm のスケールバーは W×L/S px。トリミング前の横幅を使う。
