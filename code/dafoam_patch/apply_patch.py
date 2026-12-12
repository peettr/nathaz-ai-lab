#!/usr/bin/env python3
"""R50.2 S0-b: produce patched copies of four DAFoam v5.1.1 files from originals.
usage: apply_patch.py <orig src root> <out src root>   (both = .../repos/dafoam/src)
Each edit must match exactly once, otherwise abort."""
import sys, pathlib
O, N = map(pathlib.Path, sys.argv[1:3])
def edit(rel, pairs):
    t = (O / rel).read_text()
    for a, b in pairs:
        c = t.count(a)
        if c != 1: sys.exit(f'{rel}: anchor found {c} times: {a[:60]!r}')
        t = t.replace(a, b)
    (N / rel).parent.mkdir(parents=True, exist_ok=True); (N / rel).write_text(t); print('patched', rel)
edit('adjoint/Make/files', [('DAModel/DATurbulenceModel/DASpalartAllmarasFv3.C\n',
  'DAModel/DATurbulenceModel/DASpalartAllmarasFv3.C\nDAModel/DATurbulenceModel/DASpalartAllmarasR50.C\n')])
edit('newTurbModels/incompressible/Make/files', [('makeSpalartAllmarasFv3Incompressible.C\n',
  'makeSpalartAllmarasFv3Incompressible.C\nmakeSpalartAllmarasR50Incompressible.C\n')])
edit('newTurbModels/compressible/Make/files', [('makeSpalartAllmarasFv3Compressible.C\n',
  'makeSpalartAllmarasFv3Compressible.C\nmakeSpalartAllmarasR50Compressible.C\n')])
edit('adjoint/DAModel/DATurbulenceModel/DATurbulenceModel.H', [(
'''    virtual void getTurbConvOverProd(volScalarField& CoP) const;
''','''    virtual void getTurbConvOverProd(volScalarField& CoP) const;

    /// R50.2: tanh(r) of the SA variant, for DARegression feature tanhRSA
    virtual void getTurbTanhR(volScalarField& tanhR) const;
''')])
edit('adjoint/DAModel/DATurbulenceModel/DATurbulenceModel.C', [(
'''void DATurbulenceModel::getTurbConvOverProd(volScalarField& CoP) const
{''','''void DATurbulenceModel::getTurbTanhR(volScalarField& tanhR) const
{
    FatalErrorIn("DATurbulenceModel::getTurbTanhR")
        << "Child class not implemented!"
        << abort(FatalError);
}

void DATurbulenceModel::getTurbConvOverProd(volScalarField& CoP) const
{''')])
edit('adjoint/DARegression/DARegression.C', [
('''            else if (modelType_[modelName] == "radialBasisFunction")
            {
                nRBFs_.set(modelName, modelSubDict.getLabel("nRBFs"));
            }''','''            else if (modelType_[modelName] == "radialBasisFunction")
            {
                nRBFs_.set(modelName, modelSubDict.getLabel("nRBFs"));
            }
            else if (modelType_[modelName] == "polyTanh")
            {
                // R50.2: output = outputScale*(tanh(sum_k theta_k phi_k(features)) + outputShift),
                // phi = {1, f_j, f_j f_k (j<=k)}; no extra entries needed
            }'''),
('''        else if (inputName == "PoD")
        {''','''        else if (inputName == "tanhRSA")
        {
            // R50.2: tanh(r) of the SA variant
            daModel_.getDATurbulenceModel().getTurbTanhR(features_[modelName][idxI]);
            forAll(features_[modelName][idxI], cellI)
            {
                features_[modelName][idxI][cellI] = (features_[modelName][idxI][cellI] + inputShift_[modelName][idxI]) * inputScale_[modelName][idxI];
            }
            features_[modelName][idxI].correctBoundaryConditions();
        }
        else if (inputName == "PoD")
        {'''),
('''        else if (modelType_[modelName] == "radialBasisFunction")
        {
            label nInputs = inputNames_[modelName].size();

            // increment of the parameters for each RBF basis''','''        else if (modelType_[modelName] == "polyTanh")
        {
            label nInputs = inputNames_[modelName].size();
            forAll(mesh_.cells(), cellI)
            {
                label counterI = 0;
                scalar sumVal = parameters_[modelName][counterI++];
                for (label j = 0; j < nInputs; j++)
                {
                    sumVal += parameters_[modelName][counterI++] * features_[modelName][j][cellI];
                }
                for (label j = 0; j < nInputs; j++)
                {
                    for (label k = j; k < nInputs; k++)
                    {
                        sumVal += parameters_[modelName][counterI++] * features_[modelName][j][cellI] * features_[modelName][k][cellI];
                    }
                }
                outputField[cellI] = outputScale_[modelName] * (tanh(sumVal) + outputShift_[modelName]);
            }

            fail += this->checkOutput(modelName, outputField);

            outputField.correctBoundaryConditions();
        }
        else if (modelType_[modelName] == "radialBasisFunction")
        {
            label nInputs = inputNames_[modelName].size();

            // increment of the parameters for each RBF basis'''),
('''    else if (modelType_[modelName] == "externalTensorFlow")
    {
        // do nothing
        return 0;
    }''','''    else if (modelType_[modelName] == "externalTensorFlow")
    {
        // do nothing
        return 0;
    }
    else if (modelType_[modelName] == "polyTanh")
    {
        label nInputs = inputNames_[modelName].size();
        return 1 + nInputs + nInputs * (nInputs + 1) / 2;
    }'''),
])
