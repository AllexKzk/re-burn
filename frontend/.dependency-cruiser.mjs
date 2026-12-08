/** @type {import('dependency-cruiser').IConfiguration} */
export default {
  forbidden: [
    {
      name: "domain-no-infrastructure",
      comment: "Domain modules must not import infrastructure, adapters, API clients, stores, or UI components.",
      severity: "error",
      from: {
        path: "(^|/)domain/",
      },
      to: {
        path: "(^|/)(infrastructure|adapters|api|stores|components|views)/",
      },
    },
    {
      name: "domain-no-external-frameworks",
      comment: "Domain modules must stay pure and must not depend on Vue, Pinia, Three.js, or HTTP/AI SDKs.",
      severity: "error",
      from: {
        path: "(^|/)domain/",
      },
      to: {
        path: "node_modules/(vue|pinia|three|axios|openai|@anthropic-ai)/",
      },
    },
    {
      name: "application-no-infrastructure",
      comment: "Application modules must depend on ports/domain, not concrete infrastructure or adapters.",
      severity: "error",
      from: {
        path: "(^|/)application/",
      },
      to: {
        path: "(^|/)(infrastructure|adapters)/",
      },
    },
  ],
  options: {
    doNotFollow: {
      path: ["node_modules"],
    },
    tsPreCompilationDeps: true,
    tsConfig: {
      fileName: "tsconfig.json",
    },
    enhancedResolveOptions: {
      exportsFields: ["exports"],
      conditionNames: ["import", "require", "node", "default"],
      mainFields: ["module", "main", "types", "typings"],
    },
  },
};
