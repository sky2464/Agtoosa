# typed: false
# frozen_string_literal: true

class Agtoosa < Formula
  desc "Unified Graph-Native Engineering Operating System"
  homepage "https://github.com/sky2464/Agtoosa"
  version "0.1.6"
  license "MIT"
  # Copies from the old 1.0.0 formula count as outdated, so 'brew upgrade' replaces them.
  version_scheme 1

  on_macos do
    if Hardware::CPU.arm?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-arm64.tar.gz"
      sha256 "839d6dfa090e485bb893dd7340df44debbaea6c425ba9918aee88d28f7f831f6"
    else
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-darwin-x86_64.tar.gz"
      sha256 "40fdaf9edb15774d7c81b6ce2f47a6dae6fe2ba963fb9686fda4b6e8a790e184"
    end
  end

  on_linux do
    if Hardware::CPU.intel?
      url "https://github.com/sky2464/Agtoosa/releases/download/v#{version}/agtoosa-v#{version}-linux-x86_64.tar.gz"
      sha256 "c2ea8126158228064896dc26f61ea594f77d715aed62767580499345d53e47df"
    end
  end

  def install
    bin.install "agtoosa"
  end

  test do
    assert_match "AgToosa", shell_output("#{bin}/agtoosa version")
  end
end
