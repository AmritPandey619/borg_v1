document.getElementById("description").addEventListener("keydown", function(event) {
    if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        generateTestCase();
    }
});

function generateTestCase() {
    const description = document.getElementById("description").value;
    if (!description) {
        alert("Please enter a test description.");
        return;
    }
    
    const chatBox = document.getElementById("chat-box");
    const userMessage = document.createElement("div");
    userMessage.className = "user-message";
    userMessage.textContent = description;
    chatBox.appendChild(userMessage);
    document.getElementById("description").value = "";
    chatBox.scrollTop = chatBox.scrollHeight;
    
    fetch("/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ description })
    })
    .then(response => response.json())
    .then(data => {
        const botMessage = document.createElement("div");
        botMessage.className = "bot-message";
        botMessage.textContent = data.robot_test || "Error generating test case";
        chatBox.appendChild(botMessage);
        chatBox.scrollTop = chatBox.scrollHeight;
    })
    .catch(error => console.error("Error:", error));
}
