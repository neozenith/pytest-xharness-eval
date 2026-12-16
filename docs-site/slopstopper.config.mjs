// The site's diagrams are painted by Material for MkDocs, not by GitHub, so the contrast
// policies measure them against this site's own palette (docs/assets/site.css), read from a
// browser's computed custom properties in each scheme. Re-measure after a palette change.
import slopstopper from "@jpeakai/remark-lint-slopstopper/remark";

export default {
  plugins: [
    [
      slopstopper,
      {
        options: {
          viewer: "mkdocs-material",
          host: {
            light: {
              canvas: "#faf8fc",
              text: "#1f1a2b",
              edge: "#1f1a2b",
              nodeFill: "#526cfe1a",
              accent: "#6a2fd6",
              clusterFill: "#e4ddee",
              accentText: "#ffffff",
              line: "#6f6884",
              pageText: "#1f1a2b",
            },
            dark: {
              canvas: "#100e17",
              text: "#ece8f4",
              edge: "#ece8f4",
              nodeFill: "#526cfe1a",
              accent: "#2dd4bf",
              clusterFill: "#2c2740",
              accentText: "#ffffff",
              line: "#8f88a3",
              pageText: "#ece8f4",
            },
          },
        },
      },
    ],
  ],
};
