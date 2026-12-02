
/*
SmartForm - Frontend Controls

Connects the workout buttons to the Python backend.
*/

const statusElement = document.getElementById("status");

const startButtons = document.querySelectorAll(
  ".exercise button"
);

const stopButton = document.querySelector(".stop");

let requestInProgress = false;


function updateInterface(running, exerciseName = null) {
  startButtons.forEach((button) => {
    button.disabled = running || requestInProgress;
  });

  stopButton.disabled = !running || requestInProgress;

  if (running && exerciseName) {
    statusElement.textContent =
      `Running: ${exerciseName}`;
  } else {
    statusElement.textContent = "Ready to start";
  }
}


async function getStatus() {
  try {
    const response = await fetch("/api/status");
    const data = await response.json();

    if (!requestInProgress) {
      updateInterface(data.running, data.name);
    }

  } catch (error) {
    statusElement.textContent =
      "Unable to connect to SmartForm backend";
  }
}


async function startExercise(exercise) {
  if (requestInProgress) return;

  requestInProgress = true;

  startButtons.forEach((button) => {
    button.disabled = true;
  });

  try {
    statusElement.textContent = "Starting exercise...";

    const response = await fetch("/api/start", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ exercise })
    });

    const data = await response.json();

    if (!data.success) {
      statusElement.textContent = data.message;
    } else {
      statusElement.textContent = data.message;
    }

  } catch (error) {
    statusElement.textContent =
      "Could not start exercise. Is the server running?";
  } finally {
    requestInProgress = false;
    await getStatus();
  }
}


async function stopExercise() {
  if (requestInProgress) return;

  requestInProgress = true;

  statusElement.textContent = "Stopping exercise...";

  try {
    const response = await fetch("/api/stop", {
      method: "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({})
    });

    const data = await response.json();

    statusElement.textContent = data.message;

  } catch (error) {
    statusElement.textContent =
      "Could not contact SmartForm backend";
  } finally {
    requestInProgress = false;
    await getStatus();
  }
}


// Synchronize the browser with Python regularly.
getStatus();
setInterval(getStatus, 1000);
