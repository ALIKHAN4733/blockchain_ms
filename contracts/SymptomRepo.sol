// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

/// @title SymptomRepo
/// @notice On-chain repository of patient symptom submissions.
/// Stores only a hash of the symptom vector plus a content pointer
/// (e.g. IPFS CID) so no PHI lives on-chain. An authorized oracle
/// (the predictor service) writes the prediction result back.
contract SymptomRepo {
    struct Record {
        address patient;
        bytes32 symptomHash;
        string  cid;           // off-chain pointer to full payload
        uint64  timestamp;
        string  prediction;    // filled by oracle
        bool    governanceOk;  // guardrail pass/fail
    }

    address public immutable owner;
    address public oracle;
    uint256 public nextId;
    mapping(uint256 => Record) public records;

    event SymptomsSubmitted(uint256 indexed id, address indexed patient, bytes32 symptomHash, string cid);
    event PredictionPosted(uint256 indexed id, string prediction, bool governanceOk);
    event OracleUpdated(address indexed oracle);

    modifier onlyOwner()  { require(msg.sender == owner,  "not owner");  _; }
    modifier onlyOracle() { require(msg.sender == oracle, "not oracle"); _; }

    constructor(address _oracle) {
        owner = msg.sender;
        oracle = _oracle;
    }

    function setOracle(address _oracle) external onlyOwner {
        oracle = _oracle;
        emit OracleUpdated(_oracle);
    }

    function submitSymptoms(bytes32 symptomHash, string calldata cid) external returns (uint256 id) {
        id = ++nextId;
        records[id] = Record({
            patient: msg.sender,
            symptomHash: symptomHash,
            cid: cid,
            timestamp: uint64(block.timestamp),
            prediction: "",
            governanceOk: false
        });
        emit SymptomsSubmitted(id, msg.sender, symptomHash, cid);
    }

    function postPrediction(uint256 id, string calldata prediction, bool governanceOk) external onlyOracle {
        Record storage r = records[id];
        require(r.patient != address(0), "no record");
        require(bytes(r.prediction).length == 0, "already set");
        r.prediction = prediction;
        r.governanceOk = governanceOk;
        emit PredictionPosted(id, prediction, governanceOk);
    }
}
