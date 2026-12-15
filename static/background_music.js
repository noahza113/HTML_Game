// Background music: resumes where it left off on each page, and remembers
// whether the player muted it.
const backgroundMusic = document.getElementById("background-music");
const musicToggle = document.getElementById("background-music-toggle");
const musicEnabledKey = "backgroundMusicEnabled";
const musicPositionKey = "backgroundMusicPosition";
// Interactions that count as a user gesture, so browsers allow sound to start
const gestureEvents = ["click", "keydown", "touchend"];

function musicEnabled() {
  return localStorage.getItem(musicEnabledKey) !== "false";
}

// The icon shows the current state: 🔊 playing, 🔇 not playing
function updateMusicToggle() {
  const isPlaying = !backgroundMusic.paused;
  musicToggle.textContent = isPlaying ? "🔊" : "🔇";
  musicToggle.setAttribute("aria-pressed", String(isPlaying));
  musicToggle.setAttribute("aria-label", isPlaying ? "Mute music" : "Play music");
  musicToggle.title = isPlaying ? "Mute music" : "Play music";
}

function saveMusicPosition() {
  localStorage.setItem(musicPositionKey, String(backgroundMusic.currentTime));
}

// Browsers block sound until the player interacts with the page. If autoplay
// is refused, start the music on the player's first click or key press.
function startOnFirstGesture() {
  gestureEvents.forEach((type) => document.addEventListener(type, onFirstGesture, true));
}

function stopWaitingForGesture() {
  gestureEvents.forEach((type) => document.removeEventListener(type, onFirstGesture, true));
}

function onFirstGesture(event) {
  // The music button handles its own clicks
  if (musicToggle.contains(event.target)) {
    return;
  }
  stopWaitingForGesture();
  if (musicEnabled() && backgroundMusic.paused) {
    backgroundMusic.play().catch((error) => {
      console.warn("Could not start background music:", error);
    });
  }
}

let musicStarted = false;
function startMusic() {
  if (musicStarted) {
    return;
  }
  musicStarted = true;

  const savedPosition = Number(localStorage.getItem(musicPositionKey));
  if (
    Number.isFinite(savedPosition) &&
    savedPosition > 0 &&
    savedPosition < backgroundMusic.duration
  ) {
    backgroundMusic.currentTime = savedPosition;
  }

  if (musicEnabled()) {
    backgroundMusic.play().catch(() => {
      // Autoplay was blocked: wait for the player to interact
      startOnFirstGesture();
    });
  }
  updateMusicToggle();
}

backgroundMusic.addEventListener("play", updateMusicToggle);
backgroundMusic.addEventListener("pause", updateMusicToggle);
backgroundMusic.addEventListener("timeupdate", saveMusicPosition);
window.addEventListener("pagehide", saveMusicPosition);

if (backgroundMusic.readyState >= HTMLMediaElement.HAVE_METADATA) {
  startMusic();
} else {
  backgroundMusic.addEventListener("loadedmetadata", startMusic, { once: true });
}

musicToggle.addEventListener("click", async () => {
  stopWaitingForGesture();
  if (backgroundMusic.paused) {
    localStorage.setItem(musicEnabledKey, "true");
    try {
      await backgroundMusic.play();
    } catch (error) {
      console.error("Could not play background music:", error);
    }
  } else {
    localStorage.setItem(musicEnabledKey, "false");
    backgroundMusic.pause();
  }
  updateMusicToggle();
});

updateMusicToggle();
