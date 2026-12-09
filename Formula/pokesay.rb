class Pokesay < Formula
  desc "Pokémon-themed cowsay and cowthink"
  homepage "https://github.com/XiaoXiaoSN/pokesay"
  url "https://github.com/XiaoXiaoSN/pokesay/archive/refs/tags/v1.0.1.tar.gz"
  sha256 "0a2febe2ff7d762ae15336dc74c1d4f1e58a04f351907fd72ef4058dfa83b81a"
  license "MIT"
  revision 1

  depends_on "cowsay"

  on_macos do
    depends_on "coreutils"
  end

  def install
    pkgshare.install "cows"

    inreplace "pokemonsay.sh", /^pokemon_path=.*$/, "pokemon_path=\"#{pkgshare}/cows\""
    inreplace "pokemonsay.sh", /\bshuf\b/, "\"#{formula_opt_bin("coreutils")}/gshuf\"" if OS.mac?
    inreplace "pokemonthink.sh", "./pokemonsay.sh --think $@", "exec \"#{bin}/pokesay\" --think \"$@\""

    bin.install "pokemonsay.sh" => "pokesay", "pokemonthink.sh" => "pokethink"
  end

  test do
    assert_match "< hello >", shell_output("#{bin}/pokesay -p Pikachu hello")
    assert_match "( hello )", shell_output("#{bin}/pokethink -p Pikachu hello")
    assert_match "< random hello >", shell_output("#{bin}/pokesay random hello")

    (testpath/"Pikachu copy.cow").write((pkgshare/"cows/Pikachu.cow").read)
    assert_match "( hello )", shell_output("#{bin}/pokethink -f '#{testpath}/Pikachu copy.cow' hello")
  end
end
