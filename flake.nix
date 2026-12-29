{
  description = "Deterministic guards against risky actions by coding agents";

  inputs.nixpkgs.url = "github:NixOS/nixpkgs/nixpkgs-unstable";

  outputs =
    { self, nixpkgs }:
    let
      inherit (nixpkgs) lib;
      eachSystem = lib.genAttrs [
        "x86_64-linux"
        "aarch64-linux"
        "aarch64-darwin"
      ];
      project = (lib.importTOML ./pyproject.toml).project;
    in
    {
      packages = eachSystem (
        system:
        let
          pkgs = nixpkgs.legacyPackages.${system};
        in
        {
          default = pkgs.python3Packages.buildPythonApplication {
            pname = project.name;
            inherit (project) version;
            pyproject = true;
            src = self;

            build-system = [ pkgs.python3Packages.setuptools ];

            # Installed beside languette, not wrapped into it: the hooks look for them on the
            # agent's own PATH, and a wrapper would let the doctor find what the hooks cannot.
            # postFixup drops the wrapper nixpkgs adds, which puts python3 first on PATH.
            propagatedUserEnvPkgs = [
              pkgs.python3
              pkgs.shfmt
              pkgs.gh
            ];
            postFixup = "mv $out/bin/.languette-wrapped $out/bin/languette";

            doCheck = false; # the suite runs in CI
            pythonImportsCheck = [ "languette" ];

            meta = {
              inherit (project) description;
              homepage = project.urls.Homepage;
              license = lib.licenses.agpl3Plus;
              mainProgram = "languette";
            };
          };
        }
      );
    };
}
