const backgroundMusic = document.getElementById("background-music");
const musicToggle = document.getElementById("background-music-toggle");
const musicEnabledKey = "backgroundMusicEnabled";
const musicPositionKey = "backgroundMusicPosition";

function updateMusicToggle() {
  const isPlaying = !backgroundMusic.paused;
  musicToggle.textContent = isPlaying ? "Pause music" : "Play music";
  musicToggle.setAttribute("aria-pressed", String(isPlaying));
}

function saveMusicPosition() {
  localStorage.setItem(musicPositionKey, String(backgroundMusic.currentTime));
}

backgroundMusic.addEventListener("loadedmetadata", () => {
  const savedPosition = Number(localStorage.getItem(musicPositionKey));
  if (
    Number.isFinite(savedPosition) &&
    savedPosition > 0 &&
    savedPosition < backgroundMusic.duration
  ) {
    backgroundMusic.currentTime = savedPosition;
  }

  if (localStorage.getItem(musicEnabledKey) !== "false") {
    backgroundMusic.play().catch((error) => {
      console.warn("Background music needs a user gesture to play:", error);
      updateMusicToggle();
    });
  } else {
    updateMusicToggle();
  }
});

backgroundMusic.addEventListener("timeupdate", saveMusicPosition);
backgroundMusic.addEventListener("play", updateMusicToggle);
backgroundMusic.addEventListener("pause", updateMusicToggle);
window.addEventListener("pagehide", saveMusicPosition);

musicToggle.addEventListener("click", async () => {
  if (backgroundMusic.paused) {
    try {
      await backgroundMusic.play();
      localStorage.setItem(musicEnabledKey, "true");
    } catch (error) {
      console.error("Could not play background music:", error);
    }
  } else {
    backgroundMusic.pause();
    localStorage.setItem(musicEnabledKey, "false");
  }

  updateMusicToggle();
});
