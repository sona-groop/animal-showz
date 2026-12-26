# Animal Showz for Sona and other Linux systems, packaged with Nix.
# Uses the ready-built Linux version (AnimalShowz-Linux.tar.gz, made with
# "nvgt -c -plinux animal_showz.nvgt"), and gives it the libraries it needs.
# Speech goes to the running screen reader: Linda answers the Orca speak
# service the game uses, and so does Orca. With no screen reader running,
# it speaks through speech-dispatcher.
{ lib, stdenv, fetchurl, makeWrapper, bundle ? null
, dbus, libarchive, libx11, libxext, libxcursor, libxi, libxrandr, libxfixes
, libxscrnsaver, libxrender, libxinerama, libxkbcommon, wayland, libGL
, libpulseaudio, alsa-lib, pipewire, speechd-minimal, udev, libdecor }:

let
  version = "1.2.0";
  libs = [ dbus.lib libarchive.lib libx11 libxext libxcursor libxi libxrandr
    libxfixes libxscrnsaver libxrender libxinerama libxkbcommon wayland libGL
    libpulseaudio alsa-lib pipewire speechd-minimal udev.out libdecor ];
in stdenv.mkDerivation {
  pname = "animal-showz";
  inherit version;
  src = if bundle != null then bundle else fetchurl {
    url = "https://github.com/sona-groop/animal-showz/releases/download/v${version}/AnimalShowz-Linux.tar.gz";
    hash = "sha256-mW/PtbTb/TcqmMTIMFMmAN2Tvt5Ao8b3OUmU9lMAJJk=";
  };
  sourceRoot = ".";
  nativeBuildInputs = [ makeWrapper ];
  # The game keeps its script at the end of the program file: leave it whole.
  dontStrip = true;
  dontPatchELF = true;
  installPhase = ''
    runHook preInstall
    mkdir -p $out/share/animal-showz $out/bin $out/share/applications
    cp -r AnimalShowz sounds pictures fonts README.txt $out/share/animal-showz/
    [ -e CREDITS.txt ] && cp CREDITS.txt $out/share/animal-showz/
    chmod +x $out/share/animal-showz/AnimalShowz
    makeWrapper $out/share/animal-showz/AnimalShowz $out/bin/animal-showz \
      --chdir $out/share/animal-showz \
      --prefix LD_LIBRARY_PATH : ${lib.makeLibraryPath libs}
    install -m644 ${./animal-showz.desktop} $out/share/applications/animal-showz.desktop
    runHook postInstall
  '';
  meta = {
    description = "Accessible animal show game, played by ear or by sight";
    homepage = "https://github.com/sona-groop/animal-showz";
    license = lib.licenses.agpl3Plus;
    platforms = [ "x86_64-linux" ];
    mainProgram = "animal-showz";
  };
}
