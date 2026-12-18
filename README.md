<h1 align="center">Médaillon</h1>

<p align="center">Thème de démarrage animé pour Plymouth (Linux)</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence GPL-3.0-or-later" src="https://img.shields.io/badge/licence-GPL--3.0--or--later-blue"></a>
</p>

<p align="center">
  <img alt="Aperçu animé : le médaillon se balance, traversé par un reflet métallique" src="preview/preview.gif" width="720">
</p>

Un médaillon suspendu se balance doucement au centre de l'écran pendant le
démarrage, balayé par un reflet métallique.

- Balancier lent : ±1,6°, ±2,5 px, période de 5 s.
- Reflet diagonal de 3 s, suivi de 1,5 s de pause.
- Ombre portée, fond dégradé bleu nuit, fondu d'entrée de 0,5 s.
- Fine barre de progression au démarrage, trois points à l'arrêt.
- Champ discret pour la phrase de passe d'un disque chiffré (LUKS).
- Taille adaptée à la résolution de l'écran.
- Logo remplaçable par le vôtre (voir [Utiliser un autre logo](#utiliser-un-autre-logo)).

Le thème utilise le module `script` de Plymouth. Il est prévu pour Plymouth
0.9.5 (Linux Mint 21) et 24.x (Linux Mint 22). L'aperçu ci-dessus est simulé
par `preview.py` ; le rendu final est celui de Plymouth.

## Installer

Les images sont déjà générées : rien à compiler.

```bash
git clone https://github.com/M41ZO/plymouth-medaillon.git
cd plymouth-medaillon
```

### Linux Mint 21.x / 22.x

```bash
sudo cp -r theme/medaillon /usr/share/plymouth/themes/
sudo update-alternatives --install /usr/share/plymouth/themes/default.plymouth \
     default.plymouth /usr/share/plymouth/themes/medaillon/medaillon.plymouth 100
sudo update-alternatives --config default.plymouth      # choisir « medaillon »
sudo update-initramfs -u -k all
grep GRUB_CMDLINE_LINUX_DEFAULT /etc/default/grub       # doit contenir "quiet splash"
sudo update-grub
```

### Debian et dérivées

Ces distributions fournissent en général `plymouth-set-default-theme` :

```bash
sudo apt install plymouth plymouth-themes
sudo cp -r theme/medaillon /usr/share/plymouth/themes/
plymouth-set-default-theme                  # affiche le thème actuel : notez-le
sudo plymouth-set-default-theme -R medaillon    # -R reconstruit l'initramfs
```

Pour revenir en arrière : `sudo plymouth-set-default-theme -R <ancien thème>`.

## Régler l'animation

Les réglages sont en tête de
[`theme/medaillon/medaillon.script`](theme/medaillon/medaillon.script) :

| Réglage | Défaut | Effet |
|---|---|---|
| `MEDALLION_HEIGHT` | `0.28` | hauteur du médaillon, en fraction de l'écran |
| `SWING_DEG` | `1.6` | amplitude du balancier, en degrés (2 au maximum) |
| `SWING_PERIOD` | `5.0` | période du balancier, en secondes |
| `SHINE_DURATION` | `3.0` | durée d'un passage du reflet, en secondes |
| `SHINE_OPACITY` | `0.35` | intensité du reflet |
| `BG_TOP_*`, `BG_BOT_*` | bleu nuit | couleurs du fond dégradé |
| `PROGRESS_STYLE` | `"bar"` | `"bar"`, `"dots"` ou `"none"` |

Pour voir le résultat sans redémarrer, régénérez l'aperçu :

```bash
sudo apt install python3-pil python3-numpy
python3 preview.py 1920x1080 7       # écrit preview/preview.gif
```

Après une modification, recopiez le thème et reconstruisez l'initramfs.

## Utiliser un autre logo

Il faut un PNG à fond transparent :

```bash
python3 generate.py mon_logo.png theme/medaillon
python3 preview.py 1920x1080 7
```

`generate.py` recrée toutes les images et met à jour le bloc `GENERATED` de
`medaillon.script`. Sans argument, il repart de `source/logo.png`.

## Tester sans redémarrer

Depuis une console texte (Ctrl+Alt+F1, se connecter), pas depuis le bureau :

```bash
sudo plymouthd --debug --debug-file=/tmp/plymouth-debug.log --tty=/dev/tty1
sudo plymouth --show-splash
sleep 8
sudo plymouth display-message --text="Message de test"
sleep 3
sudo plymouth ask-for-password --prompt="Phrase de passe pour test_crypt"   # mot de passe BIDON : il est affiché en clair
sudo plymouth quit
grep -iE "script|error" /tmp/plymouth-debug.log | head
```

Retour au bureau : Ctrl+Alt+F7 (ou F8 selon la version de Mint).

## Retour au thème d'origine (Linux Mint)

```bash
sudo update-alternatives --set default.plymouth /usr/share/plymouth/themes/mint-logo/mint-logo.plymouth
sudo update-initramfs -u -k all
# désinstallation complète :
sudo update-alternatives --remove default.plymouth /usr/share/plymouth/themes/medaillon/medaillon.plymouth
sudo rm -r /usr/share/plymouth/themes/medaillon && sudo update-initramfs -u -k all
```

## Contenu du dépôt

```
plymouth-medaillon/
├── source/logo.png          # PNG d'origine (fond transparent)
├── generate.py              # génère les images + met à jour le bloc GENERATED
├── preview.py               # aperçu GIF hors Plymouth (réglages sans reboot)
└── theme/medaillon/         # -> /usr/share/plymouth/themes/medaillon/
    ├── medaillon.plymouth
    ├── medaillon.script     # réglages en tête de fichier
    ├── logo-0..16.png       # médaillon pré-incliné (-2° .. +2°, pas 0,25°)
    ├── shine-0..59.png      # reflet pré-masqué (recadré sur la bande)
    ├── shadow.png  entry.png  dot.png  bar.png
```

## Crédits

Logo : © [La Capsule](https://github.com/lacapsule), chantier d'insertion
numérique à Morlaix, utilisé avec autorisation. Il n'est sous aucune licence
libre à ce jour : toute réutilisation demande l'accord de La Capsule.

## Licence

Le code (scripts Python et script Plymouth) est un logiciel libre, distribué
sous la licence **GNU GPL version 3 ou ultérieure** (voir [`LICENSE`](LICENSE)).

Le logo (`source/logo.png`) et les images qui en sont tirées (`logo-*.png`,
aperçus) **ne sont pas couverts par cette licence** (voir
[Crédits](#crédits)). Pour redistribuer une version modifiée du thème,
remplacez-les par votre propre logo.
