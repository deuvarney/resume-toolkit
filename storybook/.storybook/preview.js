import "../../packages/outputs/src/rtk_outputs/shared.css";
import "../../packages/outputs/src/rtk_outputs/controls.js";

export default {
  globalTypes: {
    theme: {
      description: "Theme",
      toolbar: {title: "Theme", icon: "contrast", items: ["light", "dark"], dynamicTitle: true}
    }
  },
  initialGlobals: {theme: "light"},
  parameters: {layout: "padded"},
  decorators: [
    (story, context) => {
      document.documentElement.setAttribute("data-theme", context.globals.theme);
      return story();
    }
  ]
};
