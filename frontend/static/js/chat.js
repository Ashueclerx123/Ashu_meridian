const chatForm = document.getElementById("chatForm");
const chatWindow = document.getElementById("chatWindow");
const messageInput = document.getElementById("message");
const clientIdInput = document.getElementById("clientId");

function addMessage(text, sender) {
    const messageDiv = document.createElement("div");
    messageDiv.className = `message ${sender}`;
    messageDiv.textContent = text;
    chatWindow.appendChild(messageDiv);
    chatWindow.scrollTop = chatWindow.scrollHeight;
}

chatForm.addEventListener("submit", async function (event) {
    event.preventDefault();

    const message = messageInput.value.trim();
    const clientId = clientIdInput.value.trim();

    if (!message) {
        return;
    }

    addMessage(message, "user");
    messageInput.value = "";

    try {
        const response = await fetch("/main/chat", {
            method: "POST",
            headers: {"Content-Type": "application/json"},
            body: JSON.stringify({
                message: message,
                client_id: clientId || null
            })
        });

        if (!response.ok) {
            const errorText = await response.text();
            throw new Error(errorText);
        }

        const data = await response.json();

        const botText = [
            data.response,
            "",
            "--------------------",
            `Route: ${data.route}`,
            `Client ID: ${data.client_id}`,
            `Retrieved Context Count: ${data.retrieved_context.length}`
        ].join("\n");

        addMessage(botText, "bot");

    } catch (error) {
        addMessage("Error while calling API. Check terminal logs, API key, PDF ingestion, and database path.", "bot");
        console.error(error);
    }
});
