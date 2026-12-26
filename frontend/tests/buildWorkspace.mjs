import { build } from "esbuild";
import path from "node:path";

// Only the test bundle replaces Firebase. All workspace requests hit the local API.
await build({
  stdin: {
    contents: `
    import {createRoot} from "react-dom/client";
    import {MemoryRouter, Route, Routes} from "react-router-dom";
    import Project from "./src/project_folder";
    import "./src/App.css";
    import "./src/workspace.css";
    createRoot(document.getElementById("root")).render(
      <MemoryRouter initialEntries={["/project_folder/1"]}>
        <Routes><Route path="/project_folder/:folderId" element={<Project/>}/></Routes>
      </MemoryRouter>);
  `,
    loader: "jsx",
    resolveDir: process.cwd(),
  },
  bundle: true,
  jsx: "automatic",
  outfile: path.join(process.argv[2], "fixture.js"),
  define: {
    "import.meta.env.VITE_API_URL": "window.location.origin",
    "process.env.NODE_ENV": '"production"',
  },
  plugins: [
    {
      name: "fixture-auth",
      setup(b) {
        b.onResolve({ filter: /^\.\/firebase$/ }, () => ({
          path: "auth",
          namespace: "fixture",
        }));
        b.onLoad({ filter: /.*/, namespace: "fixture" }, () => ({
          contents:
            'export const auth={currentUser:{getIdToken: async()=>"fixture"}}',
        }));
      },
    },
  ],
});
