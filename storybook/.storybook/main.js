// Stories for the toolkit's own controls, styles and page layouts. They import the files the pages
// ship with, so there is nothing to keep in step.
export default {
  stories: ["../stories/**/*.stories.js"],
  addons: ["@storybook/addon-a11y"],
  staticDirs: [{from: "../generated/site", to: "/site"}],
  framework: {name: "@storybook/html-vite", options: {}},
  core: {disableTelemetry: true},
  viteFinal: async (config) => {
    config.server = {...config.server, fs: {allow: [".."]}};
    return config;
  }
};
