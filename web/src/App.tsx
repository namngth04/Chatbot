import ChatPanel from "./components/ChatPanel";

function App() {
  return (
    <div
      style={{
        minHeight: "100vh",
        display: "flex",
        flexDirection: "column",
        padding: "1.5rem",
      }}
    >
      <header style={{ marginBottom: "1rem" }}>
        <h1 style={{ margin: 0 }}>NeoSpoon Internal Chatbot</h1>
        <p style={{ margin: "0.25rem 0 0" }}>
          Hỏi đáp về chính sách, quy trình, nhân sự. Giao diện demo sử dụng SSE.
        </p>
      </header>
      <div style={{ flex: 1, display: "flex" }}>
        <ChatPanel />
      </div>
    </div>
  );
}

export default App;

