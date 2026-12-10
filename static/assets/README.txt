Art and music for the game (owner: Arielle).

The game page already uses these files:

- hamster/, cat/, dog/ — idle, catch, flinch, and faint poses for each color
- items/ — snacks and the bad stuff, including golden fried chicken
- kitchen-layers/ — the kitchen background (cozy-kitchen-smooth.webp) and the
  table/foreground layer drawn over grandpa (foreground.webp). WebP is about a
  tenth the size of the old PNGs and looks the same.
- grandpa/ — blink frames (timing is in game.js)
- music/kitchen_theme.mp3 — background music (96 kbps; it plays quietly, so a
  higher bitrate only makes the download bigger)
- sounds/ — hamster_pouch.mp3, cat_pounce.mp3, and dog_bark.mp3 for the three
  abilities

Every other sound effect is generated in static/js/game.js, so it has no file here.
