# This Cask is a partial copy from the official Homebrew repository:
# https://github.com/Homebrew/homebrew-cask/blob/main/Casks/font/font-n/font-noto-nerd-font.rb
# It installs nine selected monospaced weights to reduce the installed font set.
# The upstream tar.xz archive contains the same fonts as the ZIP in a smaller download.
#
# Terminology:
# - Noto: A font family commissioned by Google under the Apache License 2.0.
# - Noto Sans: The sans-serif (無襯線) typeface of the Noto family.
# - Mono: Refers to monospaced fonts, where every character has the same width. Ideal for coding.
# - Propo: Refers to proportional fonts, where character widths vary. Better for UI and documents.
# - Nerd Font: A font patched with a large number of developer-oriented icons and glyphs.

cask "font-noto-nerd" do
  version "3.5.1"
  sha256 "818deb4370c71315986b7d7a92c0dc508dd785a8d57f7cdfa871397a3a3834ab"

  url "https://github.com/ryanoasis/nerd-fonts/releases/download/v#{version}/Noto.tar.xz"
  name "Noto Nerd Font (Monospaced)"
  desc "Selected monospaced Noto Sans Nerd Font weights"
  homepage "https://github.com/ryanoasis/nerd-fonts"

  livecheck do
    url :url
    strategy :github_latest
  end

  font "NotoSansMNerdFontMono-Black.ttf"
  font "NotoSansMNerdFontMono-Bold.ttf"
  font "NotoSansMNerdFontMono-ExtraBold.ttf"
  font "NotoSansMNerdFontMono-ExtraLight.ttf"
  font "NotoSansMNerdFontMono-Light.ttf"
  font "NotoSansMNerdFontMono-Medium.ttf"
  font "NotoSansMNerdFontMono-Regular.ttf"
  font "NotoSansMNerdFontMono-SemiBold.ttf"
  font "NotoSansMNerdFontMono-Thin.ttf"
end
