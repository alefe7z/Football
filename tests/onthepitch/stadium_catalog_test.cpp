// Unit tests for the stadium catalogue (onthepitch/stadiumcatalog.hpp).

#include <filesystem>
#include <fstream>
#include <string>

#include <gtest/gtest.h>

#include "onthepitch/stadiumcatalog.hpp"

namespace fs = std::filesystem;

namespace {

class StadiumFolder : public ::testing::Test {
protected:
  void SetUp() override {
    root = fs::temp_directory_path() /
           ("stadiums_" + std::to_string(::testing::UnitTest::GetInstance()->random_seed()) + "_" +
            ::testing::UnitTest::GetInstance()->current_test_info()->name());
    fs::remove_all(root);
    fs::create_directories(root / "media/objects/stadiums");
  }
  void TearDown() override { fs::remove_all(root); }

  void Add(const std::string& id, const std::string& name = "", bool withObject = true) {
    const fs::path dir = root / "media/objects/stadiums" / id;
    fs::create_directories(dir);
    if (withObject)
      std::ofstream(dir / "stadium.object") << "<object></object>";
    if (!name.empty())
      std::ofstream(dir / "name.txt") << name;
  }

  fs::path root;
};

}  // namespace

TEST_F(StadiumFolder, EveryFolderWithAStadiumObjectIsAStadium) {
  Add("test", "Classic");
  Add("arena_azul", "Arena Azul");
  Add("zeta");  // no name.txt: the id is shown
  Add("no_model", "Nothing here", false);
  const auto list = StadiumCatalog::List(root.string());
  ASSERT_EQ(list.size(), 3u);
  EXPECT_EQ(list[0].id, "test");  // the default stadium comes first
  EXPECT_EQ(list[1].name, "Arena Azul");
  EXPECT_EQ(list[2].name, "zeta");
  EXPECT_EQ(list[1].objectPath, "media/objects/stadiums/arena_azul/stadium.object");
}

TEST_F(StadiumFolder, ThereIsNoLimit) {
  for (int i = 0; i < 500; i++)
    Add("stadium_" + std::to_string(i));
  EXPECT_EQ(StadiumCatalog::List(root.string()).size(), 500u);
}

TEST_F(StadiumFolder, UnsafeFolderNamesAreIgnored) {
  Add("ok-1");
  Add(".hidden");
  Add("with space");
  Add("acentuação");
  const auto list = StadiumCatalog::List(root.string());
  ASSERT_EQ(list.size(), 1u);
  EXPECT_EQ(list[0].id, "ok-1");
}

TEST_F(StadiumFolder, NamesAreCleanedAndBounded) {
  Add("a", "  Estádio do Povo  \nsecond line ignored");
  Add("b", std::string("Bad\x01\x1b[31mName"));
  Add("c", std::string(60, 'x'));
  Add("d", "ááááááááááááááááááááááááááááá");  // 2-byte characters, 58 bytes
  const auto list = StadiumCatalog::List(root.string());
  auto byId = [&](const std::string& id) {
    for (const auto& s : list)
      if (s.id == id)
        return s.name;
    return std::string();
  };
  EXPECT_EQ(byId("a"), "Estádio do Povo");
  EXPECT_EQ(byId("b"), "Bad[31mName");
  EXPECT_EQ(byId("c").size(), StadiumCatalog::kMaxNameLength);
  EXPECT_EQ(byId("d").size() % 2, 0u);  // never cut in the middle of a character
  EXPECT_LE(byId("d").size(), StadiumCatalog::kMaxNameLength);
}

TEST_F(StadiumFolder, MissingFolderGivesAnEmptyList) {
  EXPECT_TRUE(StadiumCatalog::List((root / "nowhere").string()).empty());
  EXPECT_EQ(StadiumCatalog::Choose({}, "test", 0.5), nullptr);
}

TEST_F(StadiumFolder, ChoosingAStadium) {
  Add("test", "Classic");
  Add("arena");
  Add("bowl");
  const auto list = StadiumCatalog::List(root.string());
  EXPECT_EQ(StadiumCatalog::Choose(list, "bowl", 0.0)->id, "bowl");
  EXPECT_EQ(StadiumCatalog::Choose(list, "gone", 0.0)->id, "test");  // removed: default
  EXPECT_EQ(StadiumCatalog::Choose(list, "", 0.0)->id, "test");
  EXPECT_EQ(StadiumCatalog::Choose(list, "random", 0.0)->id, list[0].id);
  EXPECT_EQ(StadiumCatalog::Choose(list, "random", 0.999)->id, list[2].id);
  EXPECT_EQ(StadiumCatalog::Choose(list, "random", 1.0)->id, list[2].id);  // clamped
}

TEST(StadiumCatalogData, TheShippedDataHasTheDefaultStadium) {
  // Run from the source tree (ctest WORKING_DIRECTORY): data/ holds the assets.
  const auto list = StadiumCatalog::List("data");
  ASSERT_FALSE(list.empty());
  EXPECT_EQ(list.front().id, StadiumCatalog::kDefaultStadium);
}
