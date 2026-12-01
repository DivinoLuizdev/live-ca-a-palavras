import React from "react";
import ReactDOM from "react-dom/client";
import "./index.css";
import Game from "./Game";
import Admin from "./Admin";

function Root() {
  const [hash, setHash] = React.useState(location.hash);
  React.useEffect(() => {
    const h = () => setHash(location.hash);
    window.addEventListener("hashchange", h);
    return () => window.removeEventListener("hashchange", h);
  }, []);
  return hash.startsWith("#/admin") ? <Admin /> : <Game />;
}

ReactDOM.createRoot(document.getElementById("root")!).render(<React.StrictMode><Root /></React.StrictMode>);
