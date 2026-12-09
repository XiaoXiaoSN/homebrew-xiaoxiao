cask "alt-tab-macos-free" do
  version "11.11.0"
  sha256 "711e481898f15e97c168a4a1c01e0fbb990ac77bb7c9a048aefe214c6bd261e5"

  url "https://github.com/filipef101/alt-tab-macos-free/releases/download/v#{version}-unlocked/AltTab-#{version}-unlocked.zip"
  name "AltTab (Unlocked)"
  desc "Unofficial AltTab build with Pro feature restrictions removed"
  homepage "https://github.com/filipef101/alt-tab-macos-free"

  livecheck do
    url :url
    regex(/^v?(\d+(?:\.\d+)+)-unlocked$/i)
    strategy :github_latest
  end

  depends_on macos: :monterey

  conflicts_with cask: "alt-tab"

  app "AltTab.app"

  caveats <<~EOS
    This is an unofficial, self-signed build that is not notarized by Apple.
    If macOS blocks it on first launch, review the app in
    System Settings > Privacy & Security and choose Open Anyway.

    Grant Accessibility permission for window switching and Screen Recording
    permission for window thumbnails in System Settings > Privacy & Security.
    Switching from the official AltTab may require re-granting permissions
    because the signing identity is different.
  EOS
end
