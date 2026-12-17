# Древо молока

Трёхмерное родословное древо молочных продуктов. Страница статическая, для GitHub Pages сборка не нужна:
`index.html`, `style.css`, `app.js`, `assets/`.

## Как менять

| Что | Где |
|---|---|
| Продукты, связи, расположение | `tools/data.py` |
| Тексты карточек | `tools/info.py` |
| 3D-модели продуктов | `tools/models.py` |
| Сцена, управление, подписи | `src/main.js` |
| Размытый лес | `tools/backdrop.py` |

```sh
npm install
pip install bpy scipy opencv-python-headless   # only to rebuild models or the forest
npm run model       # tools/*.py -> assets/tree.glb, src/data.json
npm run build       # src/main.js -> app.js
```
