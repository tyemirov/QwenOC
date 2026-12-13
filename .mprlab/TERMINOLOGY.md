# Repository Terminology

This file contains the approved technical nouns and technical verbs for repository documentation.

Use this file with `.mprlab/AGENTS.DOCS.md`. Apply the ASD-STE100 dictionary only within explicitly selected formal STE scope.

Keep this glossary focused on technical terms. For formal STE scope, use the ASD-STE100 dictionary for general words.

Give each term one meaning. Use the same term for the same concept in all documents.

## MPR Lab Technical Nouns

- `acceptance criteria`: Conditions that show that a change has the necessary behavior.
- `active issue tracker`: The canonical file that contains current work.
- `ADR`: An architecture decision record.
- `adapter`: A code unit that connects a core module to an external system.
- `agent guide`: A file that gives binding instructions to an agent.
- `API`: A repository-owned application programming interface.
- `API contract`: The canonical schema and behavior of an API.
- `ASD-STE100`: The Simplified Technical English standard for technical documentation.
- `architecture`: The structure, boundaries, and ownership of a software system.
- `App Store Connect`: The Apple service that receives and manages iOS store artifacts.
- `artifact`: A file or image that a build, release, or generator creates.
- `backlog`: The set of unresolved issues in the active issue tracker.
- `backend client`: A code unit that sends requests to a backend.
- `browser frontend`: A user interface that operates in a web browser.
- `build`: A process or output that converts source code into an artifact.
- `changelog`: A file that records completed changes for releases.
- `characterization test`: A test that records current observable behavior before a refactor.
- `CI`: The repository continuous-integration system.
- `CLI`: A command-line interface.
- `code path`: A sequence of operations in source code.
- `config`: Source-controlled configuration data.
- `container`: An isolated runtime package with an application and its dependencies.
- `contract`: A binding definition of behavior, data, or ownership.
- `credential`: A private value that an external service uses to authenticate an identity.
- `documentation`: Technical information in repository documents.
- `coverage`: Evidence that tests exercise specified behavior.
- `dependency`: An external or internal component that a system requires.
- `dependency injection`: A design that supplies a component's dependencies from outside that component.
- `deployment`: An operation that changes a runtime environment.
- `domain type`: A type that represents validated domain data.
- `EAS`: Expo Application Services for hosted build, submission, and update operations.
- `endpoint`: One HTTP API address and its operation.
- `end user`: The person who requests or receives the agent work.
- `environment file`: A private file that contains environment variable assignments.
- `environment variable`: A named process input.
- `Expo`: A framework and source config system for React Native mobile clients.
- `Expo CLI`: The Expo command-line tool for local development and native project generation.
- `file permission mode`: A number or symbol that gives filesystem access bits.
- `Google Play`: The Google service that receives and manages Android store artifacts.
- `GitHub Pages`: The GitHub service that hosts a static website from a repository branch.
- `issue`: One tracked unit of work.
- `issue tracker`: A file or system that contains issues.
- `integration test`: A test of a contract between real components through the relevant entry point, with other dependencies controlled when necessary.
- `language checker`: A tool that finds specified language errors.
- `language review`: An agent-owned examination of text against language rules and terminology.
- `manifest`: A source-controlled file that declares resources or configuration.
- `mobile client`: An application for a mobile platform.
- `mobile store artifact`: A signed `.ipa` or `.aab` file for store publication.
- `native toolchain`: The platform tools that build and sign a mobile store artifact.
- `payload`: Structured data that crosses a system boundary.
- `PDF`: A file that uses the Portable Document Format.
- `PRD`: A product requirement document.
- `private input channel`: A documented process environment, anonymous pipe, or private file input.
- `production code`: Source code that implements repository behavior outside the test suite.
- `producing agent`: The agent that creates or changes technical prose.
- `public entry point`: An interface through which a user or caller uses repository behavior.
- `pull request`: A proposed Git change for review and merge.
- `repository`: A source-controlled project and its files.
- `reference cache`: A private local directory that stores a verified official reference.
- `route`: An API or user-interface address and its handler.
- `runbook`: A technical procedure for an operator or agent.
- `runtime`: An operating instance of a service or application.
- `schema`: A machine-readable definition of structured data.
- `SHA-256`: A cryptographic digest that identifies the verified official reference.
- `source code`: Human-readable instructions that define software behavior.
- `source blocker`: A failure that prevents access to a necessary official source.
- `stack guide`: An agent guide for one language, framework, or runtime.
- `STE reference`: The verified official ASD-STE100 PDF that controls a language review.
- `store publisher`: A repository-owned tool that submits a mobile store artifact directly to its store.
- `static website`: A browser frontend that uses generated files without a website server runtime.
- `technical document`: A repository document that contains technical information or instructions.
- `technical noun`: A subject-field noun that the repository approves.
- `technical prose`: English technical text outside code and source-controlled literals.
- `technical verb`: A subject-field verb that the repository approves.
- `test-driven development`: A coding sequence that uses tests of expected behavior to guide implementation.
- `unit test`: An in-process test of a unit's observable behavior with controlled dependencies.
- `validation`: Evidence that a change obeys its current contract.
- `worktree`: A Git checkout that has its own working directory.
- `website hostname`: The hostname that identifies a public static website.

- `prose block`: A complete paragraph, heading, list item, or table cell that the language command examines.
- `section mode`: The procedural or descriptive classification assigned to a document section.

- `correction request`: One prose block, its language findings, and relevant reference context sent to a model.
- `correction round`: One model response and the language checks that examine it.
- `protected literal`: Source text whose exact content the correction command retains.
- `meaning marker`: A number, negative term, condition, or obligation term that the correction command compares.
- `modal editor`: A modal that creates or changes application data.
- `interface style`: The visual and navigation approach of an application or screen: `native` or `artistic`.
- `navigation chrome`: The bars, toolbars, and controls that surround screen content and let the user move between screens.
- `MPR Lab governance block`: The root `AGENTS.md` text between the `<!-- BEGIN MPRLAB-GOVERNANCE -->` and `<!-- END MPRLAB-GOVERNANCE -->` markers. The normalizer replaces this text.

- `end-to-end test`: A test of a complete user or caller workflow through the application entry point.
- `test double`: A substitute for a dependency during a test.
- `test pyramid`: A strategy with many fast unit tests, fewer integration tests, and a small number of end-to-end tests.
- `test shim`: A test-scoped patch or wrapper that redirects a dependency call.

## Repository Technical Nouns

Add repository-specific technical nouns below this line.

- `account`: The name and data that identify a person on an external system, such as Google.
- `agreement`: A contract that gives a person the right to use the code for commercial work.
- `authorization`: The check that shows a person can do an operation.
- `backend`: The program that serves model inference to the agent.
- `benchmark`: A measured value that compares model speed or quality.
- `command`: An instruction that a shell executes.
- `coding`: The work of writing and changing source code.
- `commercial`: A use of the code that the PolyForm Noncommercial License 1.0.0 does not give.
- `compaction`: The automatic reduction of conversation content to fit the context budget.
- `context`: The conversation content and system instructions that the model receives.
- `contribution`: An original work that a person submits for inclusion in the repository.
- `contributor`: A person who submits a contribution.
- `conversation`: One OpenCode session and its saved content.
- `deleting session`: The session that runs the procedure.
- `DFlash 2`: The draft model system that Splash uses for speculative decoding.
- `diagnostics`: The checks and reports that show the state of the installation.
- `draft`: A first copy of an email or record that a person can change.
- `email`: What a person sends to a person over the internet.
- `fragment`: One part of a divided value.
- `generation`: The output that a model makes from input.
- `GGUF`: The file format that stores quantized model weights.
- `grant`: The right that Google gives an account for a set of scopes.
- `GPU offload`: The use of the GPU for model inference.
- `history`: A file that stores the commands a person enters in a terminal.
- `inference`: The process that a model uses to create output from input.
- `internet`: The public network that connects external services.
- `launcher`: A command that starts one configured agent.
- `license`: The legal terms that govern use of the repository.
- `line`: One unit of content in a file that ends at a line break.
- `log`: A file that a program writes to as it works.
- `marker`: The data that shows that Chrome remote debugging is on.
- `MCP`: The Model Context Protocol that connects the agent to external tools.
- `measurement`: One recorded value from a benchmark.
- `model`: A program that creates content from input.
- `model package`: The weights, tokenizer, and metadata that an inference runtime loads.
- `MTP`: Multi-Token Prediction, the Qwen feature that predicts multiple tokens per step.
- `MTP head`: The model component that produces the MTP predictions.
- `network`: A group of systems that give data to each other.
- `offline`: A state with no internet connection.
- `OAuth token`: A credential that an MCP server uses for Google authorization.
- `privacy`: The protection of personal data from unauthorized access.
- `project`: The set of work that a person does in one location.
- `profile`: A named set of agent configuration values.
- `provider`: The service or source that supplies a model.
- `quantization`: The numerical representation of model weights at a specified precision.
- `reasoning effort`: The model setting that controls the extent of reasoning before an answer.
- `request`: A call that a client sends to a server.
- `scope`: The set of operations that an authorization gives.
- `security`: The protection of the system and its data from harm.
- `session`: One conversation in the OpenCode database.
- `session ID`: A code that identifies one session.
- `server`: A running LM Studio process that handles model requests.
- `server log`: The LM Studio file that stores model request content.
- `shell`: A program that executes commands.
- `skill`: A set of steps that the agent loads to do a type of work.
- `snapshot`: A saved copy of file content at a point in time.
- `speculative decoding`: The inference method that uses a draft model to speed up generation.
- `Splash`: The Inco AI inference runtime for supported Apple Silicon Macs.
- `system prompt`: The fixed instructions that the agent gives the model at the start of a conversation.
- `target`: The conversation that the procedure deletes.
- `terminal`: A program that displays a shell on the screen.
- `tier`: A memory-based configuration level that selects a quantization.
- `timestamp`: A date and time attached to a log line.
- `token`: The smallest unit of text that a model processes.
- `token-weighted rate`: The generation rate with the output token count as the weight for each measurement.
- `unified memory`: The memory that the CPU and GPU share on an Apple Silicon Mac.
- `vulnerability`: A weakness that a threat can exploit.
- `weights`: The numerical values that a model uses to produce output.


```text
- `term`: Definition with one meaning.
```

## MPR Lab Technical Verbs

- `archive`: Move completed history from the active issue tracker to durable storage.
- `authenticate`: Confirm the identity of a client or user.
- `authorize`: Confirm that an identity can do an operation on a resource.
- `build`: Convert source code into an executable or generated artifact.
- `cache`: Store a verified reference outside a target repository for repeated use.
- `commit`: Record a Git change in repository history.
- `configure`: Set source-controlled values that control system behavior.
- `deploy`: Change a runtime environment to use a specified artifact and configuration.
- `file`: Add an issue to the active issue tracker.
- `generate`: Create an artifact from its canonical source.
- `lint`: Use static rules to find source or document errors.
- `merge`: Add the changes from a pull request to its target branch.
- `normalize`: Change a file to obey one canonical format or contract.
- `parse`: Convert input data into a typed internal value.
- `publish`: Make an artifact available outside the source repository.
- `refactor`: Change code structure without a change to public behavior.
- `regenerate`: Create a generated artifact again from its canonical source.
- `redistribute`: Provide a third-party reference outside its approved distribution method.
- `render`: Convert source data into a visible or machine-readable output.
- `retrieve`: Get an official reference from its approved source.
- `review`: Examine an artifact against its requirements and record the result.
- `scan`: Use an automated process to find specified source patterns.
- `serialize`: Convert a typed value into a transport or storage representation.
- `validate`: Confirm that an input or artifact obeys its contract.
- `verify`: Confirm a result at its public or runtime boundary.

Use the simple present, simple past, simple future, imperative, or infinitive form of these verbs.

## Repository Technical Verbs

Add repository-specific technical verbs below this line.

```text
- `term`: Definition with one meaning and the approved verb forms.
```
