/**
 * Browser entry point: loads the shared styles and mounts App into index.html's root
 * element. Routing, authentication, and page composition begin in app/App.tsx.
 */


import { createRoot } from "react-dom/client";

import App from "./app/App";
import "./styles/index.css";

// index.html supplies this mount node. Keeping one root preserves the shared
// router/auth/theme state for the lifetime of the browser application.
createRoot(document.getElementById("root")!).render(<App />);
