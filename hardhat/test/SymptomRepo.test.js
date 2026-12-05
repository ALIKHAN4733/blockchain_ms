const { expect } = require("chai");
const { ethers } = require("hardhat");

describe("SymptomRepo", () => {
  let owner, oracle, patient, other, repo;

  beforeEach(async () => {
    [owner, oracle, patient, other] = await ethers.getSigners();
    const Repo = await ethers.getContractFactory("SymptomRepo");
    repo = await Repo.deploy(oracle.address);
    await repo.waitForDeployment();
  });

  it("stores a submission", async () => {
    const h = ethers.keccak256(ethers.toUtf8Bytes("vec"));
    await expect(repo.connect(patient).submitSymptoms(h, "ipfs://x"))
      .to.emit(repo, "SymptomsSubmitted").withArgs(1, patient.address, h, "ipfs://x");
    const r = await repo.records(1);
    expect(r.patient).to.equal(patient.address);
  });

  it("only oracle may post predictions", async () => {
    const h = ethers.keccak256(ethers.toUtf8Bytes("v"));
    await repo.connect(patient).submitSymptoms(h, "ipfs://x");
    await expect(repo.connect(other).postPrediction(1, "Panadol", true))
      .to.be.revertedWith("not oracle");
    await expect(repo.connect(oracle).postPrediction(1, "Panadol", true))
      .to.emit(repo, "PredictionPosted").withArgs(1, "Panadol", true);
  });

  it("refuses double-write of prediction", async () => {
    const h = ethers.keccak256(ethers.toUtf8Bytes("v"));
    await repo.connect(patient).submitSymptoms(h, "ipfs://x");
    await repo.connect(oracle).postPrediction(1, "Panadol", true);
    await expect(repo.connect(oracle).postPrediction(1, "Brufen", true))
      .to.be.revertedWith("already set");
  });
});
