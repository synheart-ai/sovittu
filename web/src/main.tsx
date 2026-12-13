import { render } from "preact";
import { App } from "./App";
import { applyColour, savedColour } from "./story/colours";
import "./styles.css";

applyColour(savedColour());
render(<App />, document.getElementById("app")!);
