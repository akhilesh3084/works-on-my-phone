import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The page lives at akhilesh3084.github.io/works-on-my-phone/
export default defineConfig({ base: "/works-on-my-phone/", plugins: [react()] });
