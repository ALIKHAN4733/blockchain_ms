const hre = require("hardhat");

async function main() {
  const [deployer] = await hre.ethers.getSigners();
  const oracle = process.env.ORACLE_ADDRESS || deployer.address;

  const Repo = await hre.ethers.getContractFactory("SymptomRepo");
  const repo = await Repo.deploy(oracle);
  await repo.waitForDeployment();
  const addr = await repo.getAddress();
  console.log("SymptomRepo deployed to:", addr);
  console.log("Oracle:", oracle);
}

main().catch((e) => { console.error(e); process.exit(1); });
